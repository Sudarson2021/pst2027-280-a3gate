"""Screen later WP2 windows offline. Never modify a frozen verdict or issue controls."""
from collections import Counter
from contextlib import redirect_stdout
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from wp2_sensitivity import classify, saved

require = saved.require
MS = 1_000_000
REVIEWERS = {"wp2.py": "7ec320fb20aa5582f8188acdf822d525b1548401c3f9c3388ae2ad89ea49a3bb",
             "review_g1.py": "5cd706823a757c96d2aff0832e37e7662324d90d3f83544b5ca64ae605f0e774"}
INPUTS = ("e2-control-endpoints.tsv", "du.log", "source.tsv", "ue.tsv", "xapp.log",
          "status.txt", "source-capture.log", "ue-capture.log", "e2-capture.log")


def check_audit(folder):
    ref = json.loads((saved.EVIDENCE / "wp8/graph_thresholds_20261219.json").read_text())
    require(sha256((folder/"audit.sha256").read_bytes()).hexdigest() == ref["audit_manifest_sha256"],
            "Unexpected WP8 manifest")
    import subprocess
    subprocess.run(["sha256sum", "-c", "audit.sha256"], check=True, cwd=folder)
    rows = saved.rows(folder / "counts.csv")
    require(len(rows) == len(ref["rows"]) == 12, "Incomplete WP8 grid")
    for raw, expected in zip(rows, ref["rows"]):
        require(all(raw[k] == str(v) for k, v in expected.items()), "WP8 aggregate mismatch")
        blocks = [int(raw[f"block_{i}"]) for i in range(1, 11)]
        require(all(0 <= b <= 100 for b in blocks) and sum(blocks) == expected["ge"],
                "WP8 block counts")
    print("WP8 private audit matched all 12 published rows.")


def screen(target, reference, bins, remaining_ns=None):
    """Each item is a 100 ms bin or None for incomplete packet coverage."""
    require(len(bins) == 40, "Expected 40 bins")
    for i, pair in enumerate(zip(bins, bins[1:])):
        start = 250 + i * 100
        if remaining_ns is not None and (start + 200)*MS > remaining_ns:
            status, reason = "UNKNOWN", "next_request"
        elif None in pair:
            status, reason = "UNKNOWN", "incomplete_traffic_interval"
        else:
            state, reason = classify(target, reference, pair, 1)
            status = {"VERIFIED":"MATCH", "DIVERGED":"CANDIDATE", "UNKNOWN":"UNKNOWN"}[state]
        yield start, status, reason, pair


def command_status(labels):
    require(len(labels) == 39 and set(labels) <= {"MATCH","UNKNOWN","CANDIDATE"}, "Bad labels")
    if "CANDIDATE" in labels:
        return "CANDIDATE"
    return "UNKNOWN" if "UNKNOWN" in labels else "ALL_MATCH"


def bins_for(w, slots, source, ue, ack):
    for i in range(40):
        left = ack + (250 + 100*i)*MS
        if any(ts[0] > left or ts[-1] < left + w.BIN for ts in (source, ue)):
            yield None
        else:
            yield (*w.windows(slots, left)[0], w.rates(source, left)[0], w.rates(ue, left)[0])


def replay(w, root, tmp, key, record, pair):
    cap = root / "capture"
    rows = saved.rows(cap/"results.csv")
    saved.compare(rows, record, pair, key)
    # The pinned reviewer writes results.csv. Give it a fresh destination containing
    # only links to its named read-only inputs. Never pass it the archive directory.
    work = tmp/key
    work.mkdir()
    (tmp/"schedule.csv").write_bytes((root/"schedule.csv").read_bytes())
    for name in INPUTS:
        (work/name).symlink_to(cap/name)
    with redirect_stdout(io.StringIO()):
        w.score(work)
    require(saved.rows(work/"results.csv") == rows, "Frozen replay mismatch in " + key)
    print(key, "50/50 original reviews and E2 joins reproduced")
    slots = w.load_slots(cap/"du.log")
    source, sf = w.traffic(cap/"source.tsv")
    ue, uf = w.traffic(cap/"ue.tsv")
    require(sf == uf, "Traffic flows differ")
    data, commands = [], Counter()
    for i, row in enumerate(rows):
        target, ack = int(row["maximum_pct"]), int(row["ack_ns"])
        gap = int(rows[i+1]["request_ns"])-ack if i+1 < len(rows) else None
        bins = list(bins_for(w, slots, source, ue, ack))
        labels = []
        for start, status, reason, values in screen(target, w.REFERENCE[target], bins, gap):
            labels.append(status)
            data.append(dict(run=key, attempt=int(row["attempt_id"]), target_pct=target,
                             request_frame=row["request_frame"], ack_frame=row["response_frame"],
                             frozen=row["verdict"], start_ms=start, end_ms=start+200,
                             result=status, reason=reason, bins_slots_peak_source_ue=json.dumps(values)))
        overall = command_status(labels)
        commands[overall] += 1
        if overall == "CANDIDATE":
            first = 250 + labels.index("CANDIDATE")*100
            print(key, "candidate attempt", i+1, "target", target, "first start ms", first,
                  "flagged windows", labels.count("CANDIDATE"))
    print(key, "commands", dict(commands))
    print(key, "windows", dict(Counter(x["result"] for x in data)))
    print(key, "reasons", dict(Counter(x["reason"] for x in data)))
    return data


def main(one, two, audit, output):
    roots = [Path(x).resolve() for x in (one, two)]
    audit, out = Path(audit).resolve(), Path(output)
    require(not out.exists() and not out.is_symlink() and all(
        x not in out.resolve().parents for x in [*roots, audit]), "Choose a new external CSV")
    check_audit(audit)
    pair = json.loads((saved.EVIDENCE/"wp2_replication_20261218.json").read_text())
    records = [json.loads((saved.EVIDENCE/pair["first_holdout"]).read_text()), pair]
    for root, record in zip(roots, records):
        saved.check_manifests(root, record)
        for name, digest in REVIEWERS.items():
            require(sha256((root/name).read_bytes()).hexdigest() == digest, "Reviewer mismatch")
    with TemporaryDirectory(prefix="wp2-screen-") as folder:
        tmp = Path(folder)
        for name, digest in REVIEWERS.items():
            content = (roots[0]/name).read_bytes()
            require(sha256(content).hexdigest() == digest, "Reviewer changed")
            (tmp/name).write_bytes(content)
        sys.path.insert(0, str(tmp))
        import wp2 as w
        require(w.BIN == 100*MS and w.GUARD == 50*MS and w.ROOT == tmp, "Unexpected reviewer")
        data = []
        for i, (root, record) in enumerate(zip(roots, records), 1):
            data.extend(replay(w, root, tmp, f"run{i}", record, pair))
    require(len(data) == 3900, "Incomplete screen")
    with out.open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(data[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(data)
    print("100 archived commands, 3,900 overlapping windows. Frozen labels unchanged.")
    print("Candidates require independent review. No live control or confirmed divergence.")


if __name__ == "__main__":
    if len(sys.argv) != 5:
        raise SystemExit("Usage: wp2_persistence.py RUN1 RUN2 WP8_AUDIT NEW_CSV")
    main(*sys.argv[1:])
