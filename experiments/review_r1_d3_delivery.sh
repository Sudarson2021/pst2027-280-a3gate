#!/usr/bin/env bash
# Read completed captures only. No service changes or commands to the testbed.
set -euo pipefail
umask 077
export LC_ALL=C
cd "$(dirname "$0")/.."
base="$HOME/Downloads/ric-graded-assurance/evidence"
run="$base/r1-d3-live-uC9ZvD"
audit="$base/r1-d3-timing-Mzlp4N"
sha256sum -c - <<'PINS'
697f0bdb43f71fdb59143cac254afc6ead09f75cd1bbc094d26bfad15a1ff7fb  experiments/r1_d3_delivery.py
9918c66ae0a9656a32af555945ce79da31f2d50fe353938ded7c3f6f3798358a  experiments/test_r1_d3_delivery.py
b925d0c4d1bb0aa11735a9279a697b2a3193e8d298c4cb377f4a287e77efba94  experiments/r1_d3_scope.py
86ae87692f6b3fbe46b7e125a8c75c9ba7c89153e039d78519469571eac274d7  experiments/r1_loaded.py
5c97a51fef5de7dc25e8924ed3d4f38aa74bf7416609fbae1ff2ed83a1bfc42a  experiments/r1_restart_review.py
1c6ebf16853f938478a52b3b50d476d38c67664ca998c3e8cc4a3154b52ddefc  experiments/compare_wp2.py
15883eaa8d2a09727e710dbd792b8d2d10cf91ac019bd5a15d319985f551d2d2  experiments/r1_recovery_checks.py
3aca4b3da9a5ca18e581bc607dd7fa81203a7bd2d7da508ca957114bc24116ce  experiments/r1_ue_check.py
a1fbaeaa13226d5f96df99db7ae17abbbfd590108ed76bd2e98e545ecedb7cc4  evidence/r1_d3_pilot_20261219.json
6344807870edcf156e456b9ddfb0618de4c5e0b185a4004e35fe662fd17c525a  evidence/r1_d3_timing_20261219.json
PINS
command -v tshark >/dev/null
out=$(mktemp -d "$base/r1-d3-delivery-XXXXXX")
echo "Private evidence: $out"
git rev-parse HEAD | tee "$out/commit.txt"
python3 -IB experiments/test_r1_d3_delivery.py -v 2>&1 | tee "$out/tests.txt"
python3 -IBu experiments/r1_d3_delivery.py "$run" "$audit" "$out" 2>&1 | tee "$out/summary.txt"
cd "$out"
sha256sum commit.txt tests.txt delivery.json summary.txt > delivery.sha256
sha256sum -c delivery.sha256
sha256sum delivery.sha256
echo '=== END D3 DELIVERY REVIEW ==='
