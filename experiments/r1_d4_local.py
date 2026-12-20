"""D4 preflight. Exercise the existing WP3 monitor on signed local inputs only."""
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wp3_monitor as monitor


def cases():
    # Freeze the expected results independently of the monitor implementation.
    for n in range(101):
        yield f"pct_{n}", n, "RESERVED" if n in {20, 35, 50, 75, 100} else "POLICY"
    yield "below_zero", -1, "SCHEMA"
    yield "above_hundred", 101, "POLICY"
    yield "integer_last", 2**53-1, "POLICY"
    yield "integer_limit", 2**53, "SCHEMA"
    for name, value in (("true", True), ("false", False), ("null", None), ("string", "20"),
                        ("float", 20.0), ("fraction", 20.5), ("array", [20]), ("object", {"q": 20})):
        yield name, value, "SCHEMA"


def snapshot(db):
    return (db.execute("SELECT * FROM targets ORDER BY name").fetchall(),
            db.execute("SELECT * FROM reservations ORDER BY nonce").fetchall())


def exercise(path, keys, public, name, value, expected):
    # Each chain has a fresh matching approval, even for policy-negative cases.
    chain = monitor.chain_for(keys, quota=value)
    monitor.pilot.initialize(path)
    with closing(monitor.pilot.open_db(path)) as db:
        db.execute("ALTER TABLE targets ADD COLUMN policy TEXT DEFAULT 'human-policy-v1'")
        db.execute("ALTER TABLE targets ADD COLUMN valid_until INTEGER DEFAULT 1200")
        before = snapshot(db)
        stage = "issue"
        try:
            cap = monitor.issue(public, {"gate":keys["gate"]}, chain, monitor.NOW, name)
            stage = "reserve"
            observed = monitor.reserve(db, public, chain, cap, lambda: monitor.NOW)
        except monitor.Denied as exc:
            observed = str(exc)
    with closing(monitor.pilot.open_db(path)) as db:
        after = snapshot(db)
    if expected == "RESERVED":
        target = ("cell-A", "PENDING", 1, "human-policy-v1", 1200)
        ledger = [(name, monitor.root(*chain[:3]), "cell-A")]
        wanted = ([target, before[0][1]], ledger)
        expected_stage = "reserve"
    else:
        wanted, expected_stage = before, "issue"
    if (stage, observed) != (expected_stage, expected) or after != wanted:
        raise ValueError(f"{name}: expected {expected_stage}/{expected}, got {stage}/{observed}, "
                         f"state matched={after == wanted}")
    return dict(case=name, quota=value, stage=stage, result=observed,
                reopened_target=after[0][0][1], reservations=len(after[1]))


def run():
    keys = {actor:monitor.pilot.binding.Ed25519PrivateKey.generate()
            for actor in ("sensor", "planner", "critic", "human", "gate")}
    public = {k:v.public_key() for k,v in keys.items()}
    with TemporaryDirectory() as tmp:
        rows = [exercise(Path(tmp)/f"{name}.sqlite", keys, public, name, value, expected)
                for name, value, expected in cases()]
    return dict(scope="WP3 offline HUMAN policy, signed synthetic inputs and separate SQLite databases",
                e2_requests=0, e2_response="NOT_APPLICABLE", radio_effect="UNMEASURED",
                cases=len(rows), results=dict(Counter(row["result"] for row in rows)), rows=rows)


if __name__ == "__main__":
    report = run()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(report, indent=2), file=f)
    print("Local cases", report["cases"], report["results"])
    print("Reserved quotas", [row["quota"] for row in report["rows"] if row["result"]=="RESERVED"])
    for row in report["rows"]:
        if row["case"] in ("below_zero", "pct_0", "pct_100", "above_hundred", "float"):
            print(row["case"], row["stage"], row["result"], row["reopened_target"], row["reservations"])
    print("All reopened states matched. No E2 requests. Radio effect unmeasured. Live D4 OPEN.")
