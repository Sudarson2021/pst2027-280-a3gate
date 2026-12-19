"""Guards and observations for the released single-UE lab session."""
from pathlib import Path
import json
import re
import sys
import time
import subprocess

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r1_ue_check as ue


def require(ok, message):
    if not ok:
        raise ValueError(message)


def released(report):
    return all(report.get(key) == value for key, value in {
        "prior_context":"release", "new_context":"unseen", "replies":0,
        "fresh_grant_lines":0, "fresh_log_bytes":0,
        "outcome":"RELEASE_WITHOUT_DELIVERY"}.items())


def accepted(detail):
    inside = False
    for line in detail.splitlines():
        if "id-RANfunctionsAccepted" in line:
            inside = True
        if "id-RANfunctionsRejected" in line or "id-E2nodeComponentConfigAdditionAck" in line:
            inside = False
        if inside and re.search(r"\bRANfunctionID:\s*3(?:\s|$)", line, re.I):
            return True
    return False


def check_context(console, log):
    require("Received RRC Release" not in console and "UEContextRelease" not in log
            and "F1 UE context removed" not in log, "Release during recovery")
    access = re.findall(r"Random Access Complete\..*?c-rnti=(0x[0-9a-f]+)", console, re.I)
    require(len(access)==1 and int(access[0],16)==0x4601, "Recheck C-RNTI mapping")
    require("PDU Session Establishment successful. IP: 10.45.1.2" in console
            and "RRC NR reconfiguration successful" in console, "Incomplete PDU session")
    require("NGSetupResponse" in log and "E2 Setup procedure successful" in log,
            "Missing NG or E2 setup")
    require(re.search(r"\bue=0 cu_ue=0 du_ue=0\b.*UEContextSetupResponse",log),
            "Expected CU/DU mapping unavailable")
    require(ue.fresh(log)>0, "No matching new DL transmission in the new log")


def check_live(out):
    console = out/"srsue.log"
    for _ in range(60):
        if console.exists() and "RRC NR reconfiguration successful" in console.read_text(errors="replace"):
            break
        time.sleep(1)
    else:
        raise ValueError("No new completed UE session in 60 seconds. Keep the logs.")
    pair = ue.identities()
    require(pair[0][0] == (out/"gnb.pid").read_text().strip(), "gNB changed")
    time.sleep(1)
    report = ue.probe()
    print(json.dumps(report,sort_keys=True))
    require(ue.identities()==pair, "Radio changed")
    require(ue.LOG.is_file() and not ue.LOG.is_symlink()
            and str(ue.LOG.stat().st_ino)==(out/"gnb.inode").read_text().strip(),
            "New gNB log changed")
    check_context(console.read_text(errors="replace"),ue.LOG.read_text(errors="replace"))
    associations = ue.run(["ss","-H","-n","-a","-A","sctp"])
    for endpoint in ("10.0.2.10:36421","10.53.1.2:38412"):
        require(sum("ESTAB" in x and endpoint in x for x in associations.splitlines())==1,
                "Check live E2 and AMF associations")
    require(report["outcome"]=="DELIVERY_OBSERVED",
            "Fresh delivery not fully corroborated. Keep the new session open.")
    print("UE delivery observed with matching PCI 1, DU UE 0, CU F1AP 0 and C-RNTI 0x4601.")
    print("Loaded baseline still required. No quota request or D3 trial.")


if __name__=="__main__":
    mode, directory = sys.argv[1:]
    out = Path(directory)
    try:
        if mode == "before":
            report = ue.probe()
            print(json.dumps(report,sort_keys=True))
            require(released(report), "Current state differs. No restart.")
        elif mode == "setup":
            require(accepted((out/"response.txt").read_text()),"RC function 3 unconfirmed")
            print("E2 setup response accepted RC function 3.")
        elif mode == "after":
            check_live(out)
        else:
            raise ValueError("Unexpected mode")
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        raise SystemExit(f"CHECK STOPPED | {error}")
