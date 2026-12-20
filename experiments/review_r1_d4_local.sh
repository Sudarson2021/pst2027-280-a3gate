#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
base="$HOME/Downloads/ric-graded-assurance/evidence"
first="$base/r1-d2-attribution-DmaxiK"
second="$base/r1-d2-attribution-XdZyuQ"
sha256sum -c - <<'PINS'
891ae54cc4e6bb2ddc167131dbcea32c399bad5f80e064e948fb2905b1d972e2  experiments/r1_d4_local.py
ca018622546f3356e8a9a8bff337ce1cfd0dff8ef3f91efda7a29ad756c2095e  experiments/test_r1_d4_local.py
c76e5b03ee6d356d4053b37dbbd052ed93deff0080b94f6a35695591a40d7b3b  experiments/wp3_monitor.py
0d6ee6e5a9cccb8f348fea4672f9ae06ee7ea9482a83931e28f137523436bbd6  experiments/wp3_reservation.py
049ede4596f47eb4a5a3dad1b4a790603af2b875cff4e0e3e556ddd697b55339  experiments/wp3_bindings.py
4b3f09ff7169065b392a07d3d649d834abc565c501063af556bd25c1c4de9bac  evidence/r1_d2_attribution_laptop_20261220.json
6cba66ddb1137d5916d44a27a3607589dffe54e074b22359f5c0cc4326cd6f81  evidence/r1_d4_local_20261220.json
PINS
echo '=== D2 FILE COMPARISON ==='
verify_archive() (
    cd "$1"
    printf '%s  attribution.sha256\n' "$2" | sha256sum -c -
    sha256sum -c attribution.sha256
    sha256sum -c - <<'OUTPUT'
275599470d3a9588f467df118cd0e7660a480d8100d1dc885264febab45c9962  report.json
717efd2b584103863e233f676a7962a1deeed8fbf7887d4ad9d6bb86ea89d66a  summary.txt
OUTPUT
)
verify_archive "$first" 8704515d01123138effda58abc27129787c894f02ee52f8d2343de142c5fef7d
verify_archive "$second" 8b8204902820bfc5aaf32e77ed257f1b2f43b5f0020a2971f84303b79dff7bbf
cmp "$first/report.json" "$second/report.json"
cmp "$first/summary.txt" "$second/summary.txt"
echo "Both D2 reports and summaries match byte for byte."
out=$(mktemp -d "$base/r1-d4-local-XXXXXX")
echo "Private evidence: $out"
{
    git rev-parse HEAD
    date -u +%FT%TZ
    python3 -IB -c 'import cryptography, sqlite3, platform; print("Python",platform.python_version(),"SQLite",sqlite3.sqlite_version,"cryptography",cryptography.__version__)'
    echo "Both D2 manifests and reconstructed output hashes matched."
} | tee "$out/environment.txt"
python3 -IB experiments/test_r1_d4_local.py -v 2>&1 | tee "$out/tests.txt"
echo '=== D4 LOCAL VALIDATION ==='
python3 -IB experiments/r1_d4_local.py "$out/results.json" | tee "$out/summary.txt"
cmp "$out/results.json" evidence/r1_d4_local_20261220.json
echo 'D4 reference report matched.'
cd "$out"
sha256sum environment.txt tests.txt results.json summary.txt > local.sha256
sha256sum -c local.sha256
sha256sum local.sha256
echo '=== END D4 LOCAL ==='
