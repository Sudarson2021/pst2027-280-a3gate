"""Offline archive comparison and an independent synthetic attribution fixture."""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

EVIDENCE = Path(__file__).resolve().parents[1] / "evidence"
RUNS = ("run1", "run2")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text())


def rows(path):
    with path.open(newline="") as stream:
        data = csv.DictReader(stream)
        require(data.fieldnames and len(data.fieldnames) == len(set(data.fieldnames)), "Bad header")
        return list(data)


def index(data, left, right):
    table = {}
    for row in data:
        key = row["run"], int(row[left]), int(row[right])
        require(key not in table and None not in row and None not in row.values(), "Duplicate or malformed row")
        table[key] = row
    expected = {(run, i, i+1) for run in RUNS for i in range(1, 50)}
    require(set(table) == expected, "Incomplete or unexpected pair grid")
    return table


def join(control, replay):
    ref = read(EVIDENCE / "r1_d2_control_20261219.json")
    wp = read(EVIDENCE / "wp3_readback_laptop_20261219.json")
    targets = read(EVIDENCE / "wp2_replication_20261218.json")["targets_pct_in_order"]
    d = index(control, "first", "second")
    w = index(replay, "previous", "next")
    counts, exceptions = Counter(), []
    for run in RUNS:
        summary, prior = ref["runs"][run], wp["runs"][run]
        results, decisions, exclusions = Counter(), Counter(), []
        for i in range(1, 50):
            key = run, i, i+1
            a, b = d[key], w[key]
            pair = tuple(targets[i-1:i+1])
            require(pair == (int(a["earlier_pct"]), int(a["later_pct"])) ==
                    (int(b["prior_pct"]), int(b["next_pct"])), f"Quota mismatch {key}")
            require(a["earlier_verdict"] == b["frozen"], f"Prior verdict mismatch {key}")
            if i > 1:
                require(d[run, i-1, i]["later_verdict"] == b["frozen"], f"Broken chain {key}")
            else:
                require(all(json.loads(a[name]) == summary["first_pair"][name]
                            for name in ("before", "after")), "First pair changed")
            require({a["earlier_verdict"], a["later_verdict"], b["recent"]} <=
                    {"UNKNOWN", "VERIFIED"}, f"Unexpected verdict {key}")
            result = a["comparison"]
            qualified = result != "UNKNOWN"
            if qualified:
                direction = "ABOVE" if pair[1] > pair[0] else "BELOW"
                require(a["earlier_verdict"] == a["later_verdict"] == "VERIFIED"
                        and result == direction + "_EARLIER_BAND", f"Unexpected comparison {key}")
            else:
                exclusions.append([i, i+1, a["reason"]])
            # Admission uses only evidence available before the next request.
            reserved = b["frozen"] == b["recent"] == "VERIFIED"
            require(b["refresh"] == ("RESERVED" if reserved else "STATE_BLOCKED"),
                    f"Refresh decision mismatch {key}")
            if not reserved:
                require(all(b[k] == str(v) for k, v in prior["blocked_pair"].items()),
                        f"Unexpected block {key}")
            results[result] += 1
            decisions[b["refresh"]] += 1
            cell = ("qualified" if qualified else "unknown") + ("_reserved" if reserved else "_blocked")
            counts[cell] += 1
            if not (qualified and reserved):
                exceptions.append([run, i, i+1, result, a["reason"], b["frozen"], b["recent"],
                                   b["reason"], b["refresh"]])
        require(dict(results) == summary["outcomes"] and exclusions == summary["exclusions"]
                and dict(decisions) == prior["refresh"], "Published run counts or exclusions differ")
    return {"counts": dict(counts), "exceptions": exceptions}


# Constructed examples only. The observer is trusted to bind the writer to
# the captured transaction. The issued quota and grant peaks alone cannot do so.
TRACE = [dict(session="toy-session", target="toy-ue", request=i, ack=i+1,
              quota=q, peak=p) for i, q, p in ((1, 20, 10), (3, 35, 18))]


def message(role, event, writer):
    return json.dumps(["synthetic-d2-v1", role, event, writer],
                      sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def attribute(trace, records, keys):
    unknown = "UNATTRIBUTED"
    if trace != TRACE or len(records) != 2:
        return unknown
    try:
        raw = [keys[k].public_bytes(Encoding.Raw, PublicFormat.Raw) for k in ("operator","observer","A","B")]
        if len(set(raw)) != len(raw):
            return unknown
        names = []
        for event, record in zip(trace, records):
            name = record["writer"]
            if name not in ("A", "B"):
                return unknown
            command = {k:event[k] for k in ("session", "target", "request", "quota")}
            for role, signer, payload in (("approve", "operator", command),
                                          ("release", name, command),
                                          ("observe", "observer", event)):
                keys[signer].verify(record[role], message(role, payload, name))
            names.append(name)
    except (KeyError, InvalidSignature, TypeError, ValueError):
        return unknown
    return "SAME_WRITER" if names[0] == names[1] else "DISTINCT_WRITERS"


def fixture():
    secret = {k:Ed25519PrivateKey.generate() for k in ("operator", "observer", "A", "B")}
    public = {k:v.public_key() for k,v in secret.items()}

    def record(event, writer):
        cmd = {k:v for k,v in event.items() if k not in ("peak", "ack")}
        return dict(writer=writer,
                    approve=secret["operator"].sign(message("approve", cmd, writer)),
                    release=secret[writer].sign(message("release", cmd, writer)),
                    observe=secret["observer"].sign(message("observe", event, writer)))

    first = record(TRACE[0], "A")
    same, other = record(TRACE[1], "A"), record(TRACE[1], "B")
    outcomes = {}

    def case(label, records, expected="UNATTRIBUTED", keys=public, trace=TRACE):
        outcomes[label] = attribute(trace, records, keys)
        require(outcomes[label] == expected, label)

    case("AA", [first, same], "SAME_WRITER")
    case("AB", [first, other], "DISTINCT_WRITERS")
    case("observations_only", [])
    case("aliased_key", [first, other], keys=dict(public, B=public["A"]))
    case("switched_label", [first, dict(other, writer="A")])
    case("wrong_approval", [first, dict(other, approve=same["approve"])])
    case("missing_ack", [first, other], trace=[TRACE[0], dict(TRACE[1], ack=None)])
    for role in ("approve", "release", "observe"):
        case("missing_"+role, [first, {k:v for k,v in other.items() if k != role}])
    for field, value in (("session", "other"), ("target", "other"), ("request", 7),
                         ("quota", 50), ("ack", 8)):
        case("wrong_"+field, [first, record(dict(TRACE[1], **{field:value}), "B")])
    return dict(scope="Synthetic fixed trace, trusted key registry and independent observer assumed",
                trace=TRACE, outcomes=outcomes)


def services(data):
    running = [row for row in data["services"] if row["state"] == "running"]
    observation = dict(status=data["status"], running_service_labels=len({r["service"] for r in running}),
                       python_runner_instances=sum(r["count"] for r in running
                                                   if r["service"] == "python_xapp_runner"),
                       approved_second_writer=data["approved_second_writer"])
    require(observation == read(EVIDENCE / "r1_d2_control_20261219.json")["service_observation"],
            "Service summary differs")
    return observation


def main(d2, wp3, out):
    ref = read(EVIDENCE / "r1_d2_control_20261219.json")
    require((d2/"commit.txt").read_text().strip() == ref["commit"]
            and read(d2/"control.json") == ref["report"], "Control reference mismatch")
    observation = services(read(d2/"services.json"))
    paired = join(rows(d2/"pairs.csv"), rows(wp3/"pairs.csv"))
    print("98 archived pairs | D2 comparison x WP3 refreshed reservation", paired["counts"])
    print("run first second comparison reason frozen recent recent_reason refresh")
    for row in paired["exceptions"]:
        print(*row)
    synthetic = fixture()
    require(synthetic == read(EVIDENCE/"r1_d2_attribution_fixture_20261219.json"),
            "Synthetic report mismatch")
    print("Synthetic cases", dict(Counter(synthetic["outcomes"].values())))
    with (out/"report.json").open("x") as f:
        print(json.dumps(dict(archive=paired, services=observation, synthetic=synthetic), indent=2), file=f)
    print("Second approved lab writer UNVERIFIED. D2 OPEN. No live actions or divergence claim.")


if __name__ == "__main__":
    main(*(Path(v) for v in sys.argv[1:]))
