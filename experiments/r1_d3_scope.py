"""Compare two archived E2 setups and replay the post-recovery baseline. No writes to the bench."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import r1_loaded
import r1_restart_review as restart
import r1_recovery_checks as recovery

require = restart.check
OLD_SETUP = "872fe42a164b4c61ef4c591b2a966acc5aae2fb4537514bad31222f9762767e8"
READERS = {
    "wp2.py": "7ec320fb20aa5582f8188acdf822d525b1548401c3f9c3388ae2ad89ea49a3bb",
    "review_g1.py": "5cd706823a757c96d2aff0832e37e7662324d90d3f83544b5ca64ae605f0e774",
}


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def manifest(root, name, expected):
    require(digest(root/name) == expected, f"Unexpected {name}")
    subprocess.run(["sha256sum", "--quiet", "-c", name], cwd=root, check=True)


def json_line(path):
    records = [json.loads(s) for s in path.read_text().splitlines() if s.startswith("{")]
    require(len(records) == 1, "Expected one delivery record")
    return records[0]


def check_ping(path, ref, public):
    manifest(path, "ping.sha256", ref["manifest_sha256"])
    require((path/"commit.txt").read_text().strip() == public["commit"], "Lab revision changed")
    require((path/"prior.txt").read_text().split() == [public["recovery_manifest_sha256"], "recovery.sha256"],
            "Recovery linkage differs")
    result = json_line(path/"probe.txt")
    for key in ("replies", "fresh_grant_lines", "outcome", "fresh_log_bytes"):
        require(result[key] == ref[key], "Ping record differs at " + key)
    s = (path/"probe.txt").read_text()
    rtt = re.search(r"mdev = [0-9.]+/([0-9.]+)/", s)
    require("5 packets transmitted, 5 received" in s and rtt and
            float(rtt[1]) == ref["mean_rtt_ms"], "Ping statistics differ")


def compare_setup(a, b):
    for req, response in (a, b):
        fwd, rev = restart.endpoint(req), restart.endpoint(response)
        require(fwd[:4] == rev[2:4] + rev[:2] and fwd[2:4] == ("10.0.2.10","36421"),
                "Setup endpoints do not reverse on this RIC")
        require(restart.time_ns(req) <= restart.time_ns(response), "Setup order")
    require(restart.time_ns(a[1]) < restart.time_ns(b[0]), "Setup epochs out of order")
    return dict(endpoint_changed=restart.endpoint(a[0])[:4] != restart.endpoint(b[0])[:4],
                tag_changed=any(restart.endpoint(x)[4] != restart.endpoint(y)[4] for x,y in zip(a,b)),
                ue_scope_continuity="UNESTABLISHED")


def replay(run, public):
    manifest(run, "loaded.sha256", public["loaded_manifest_sha256"])
    require(json.loads((run/"result.json").read_text()) == public["report"], "Result transcription")
    with TemporaryDirectory() as d:
        tmp = Path(d)
        for name, pin in READERS.items():
            data = (run/"readers"/name).read_bytes()
            require(hashlib.sha256(data).hexdigest() == pin, "Reader mismatch")
            (tmp/name).write_bytes(data)
        sys.path.insert(0, d)
        import wp2
        for end in ("source", "ue"):
            log = (run/(end+".log")).read_text().splitlines()
            require("0 packets dropped by kernel" in log, "Check capture drops")
            args = ["tshark","-n","-r",str(run/(end+".pcap")),"-Y","udp.length == 1208",
                    "-T","fields","-E","header=y"]
            for field in ("frame.time_epoch","udp.srcport","udp.dstport","udp.length"):
                args.extend(["-e",field])
            path = tmp/(end+".tsv")
            with path.open("xb") as out:
                subprocess.run(args, stdout=out, check=True, timeout=60)
            require(wp2.traffic(path) == wp2.traffic(run/path.name), "Packet series differs at "+end)
        (tmp/"du.log").write_bytes((run/"du.log").read_bytes())
        rebuilt = r1_loaded.review(tmp, wp2)
        require(rebuilt == public["report"], "Baseline replay mismatch")
        return rebuilt, wp2.traffic(tmp/"source.tsv")[0][0]


def mapping(path):
    # Inspect only the start of each gNB log. Absence is inconclusive.
    with path.open("rb") as f:
        data = f.read(16*1024*1024).decode(errors="replace")
    return bool(re.search(r"\bue=0 cu_ue=0 du_ue=0\b.*UEContextSetupResponse", data)
                and recovery.ue.fresh(data))


def main(base, out):
    pub = json.loads((HERE.parent/"evidence/r1_loaded_20261219.json").read_text())
    radio, run = base/"r1-radio-qs3fFo", base/"r1-check-Ql6Pz5"
    manifest(radio, "recovery.sha256", pub["recovery_manifest_sha256"])
    subprocess.run(["sha256sum","--quiet","-c","setup.sha256"], cwd=radio, check=True)
    require(recovery.accepted((radio/"response.txt").read_text()), "RC function 3 unconfirmed")
    require(json_line(radio/"after.txt")["outcome"] == "DELIVERY_OBSERVED", "Recovery inconclusive")
    check_ping(base/"r1-check-Eeg8MN", pub["ping_only"], pub)
    check_ping(run, pub["pre_load_ping"], pub)
    report, first = replay(run, pub)
    print("Both ping reports, capture series and loaded bins reproduced.")
    for b in report["bins"]:
        print("Offset {start_ms} ms | slots {slots} | peak {peak_prbs} PRBs | source {source_mbps:.3f} | UE {ue_mbps:.3f} Mbit/s".format(**b))
    old = base/"wp2-radio-87OUWY/setup.pcap"
    require(digest(old) == OLD_SETUP, "Earlier setup changed")
    a, b = [restart.inspect_setup(p) for p in (old, radio/"setup.pcap")]
    relation = compare_setup(a, b)
    require(restart.time_ns(b[1]) < first, "Baseline predates recovery")
    for name, pair in (("Previous",a),("Recovery",b)):
        print(name, "setup frames", *[x["frame.number"] for x in pair])
    print("E2 endpoint changed:",relation["endpoint_changed"],"| directional tag changed:",relation["tag_changed"])
    live = recovery.ue.LOG
    obs = {"previous": "UNAVAILABLE", "current": "UNAVAILABLE"}
    for name, path in (("previous",radio/"previous-gnb.log"), ("current",live)):
        try:
            if not path.is_file() or path.is_symlink():
                continue
            if name == "current" and str(path.stat().st_ino) != (radio/"gnb.inode").read_text().strip():
                continue
            obs[name] = "SEEN" if mapping(path) else "UNSEEN"
        except OSError:
            continue
    print("Numeric mapping and target grants in first 16 MiB of each log:",obs)
    root = base.parent/"platform/ocudu"
    pins = json.loads((HERE/"r1_d3_source.json").read_text())
    matches = {p: (root/p).is_file() and digest(root/p)==h for p,h in pins.items()}
    print(f"OCUDU source files matching the reference: {sum(matches.values())}/{len(matches)}")
    for p, ok in matches.items():
        if not ok:
            print("Review source", p)
    print("UE scope continuity UNESTABLISHED | No lower cap tested across this restart. D3 OPEN.")
    result = dict(setups=relation, mapping=obs, source_matches=matches, baseline=report,
                  quota_requests=0, d3_trial=False)
    with (out/"scope.json").open("x") as f:
        json.dump(result, f, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
