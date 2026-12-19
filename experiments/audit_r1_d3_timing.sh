#!/usr/bin/env bash
# Offline review only. Write to a fresh sibling directory, never to the pilot.
set -euo pipefail
umask 077
export LC_ALL=C
cd "$(dirname "$0")/.."
base="$HOME/Downloads/ric-graded-assurance/evidence"
run="$base/r1-d3-live-uC9ZvD"
sha256sum -c - <<'PINS'
83219d3b51a0eab0ce2955c1d91c3784f5a75ec9b25edbd0afb46f2fe5c656d4  experiments/audit_r1_d3_timing.py
f1c9cd4e57afb2f6960b777eba359cbb9cfd6f0f5d180488d0d902f602aa8beb  experiments/test_r1_d3_timing.py
7703ca9be6b18e56cedc4c02b68aee30fa04635c1564f79ba49007a99a33e6c5  experiments/r1_d3_measure.py
5c97a51fef5de7dc25e8924ed3d4f38aa74bf7416609fbae1ff2ed83a1bfc42a  experiments/r1_restart_review.py
1c6ebf16853f938478a52b3b50d476d38c67664ca998c3e8cc4a3154b52ddefc  experiments/compare_wp2.py
15883eaa8d2a09727e710dbd792b8d2d10cf91ac019bd5a15d319985f551d2d2  experiments/r1_recovery_checks.py
3aca4b3da9a5ca18e581bc607dd7fa81203a7bd2d7da508ca957114bc24116ce  experiments/r1_ue_check.py
a1fbaeaa13226d5f96df99db7ae17abbbfd590108ed76bd2e98e545ecedb7cc4  evidence/r1_d3_pilot_20261219.json
PINS
verify_pilot() (
  cd "$run"
  sha256sum -c - <<'PRIVATE'
82371f753aebae7edb967f5e3fcfafd0addc8e1ed4a57a0de3c40363a595cc6e  pilot.sha256
7ec320fb20aa5582f8188acdf822d525b1548401c3f9c3388ae2ad89ea49a3bb  readers/wp2.py
5cd706823a757c96d2aff0832e37e7662324d90d3f83544b5ca64ae605f0e774  readers/review_g1.py
PRIVATE
  sha256sum -c --quiet pilot.sha256
)
verify_pilot
command -v tshark >/dev/null
out=$(mktemp -d "$base/r1-d3-timing-XXXXXX")
echo "Private evidence: $out"
git rev-parse HEAD | tee "$out/commit.txt"
python3 -IB experiments/test_r1_d3_timing.py -v 2>&1 | tee "$out/tests.txt"
python3 -IBu experiments/audit_r1_d3_timing.py "$run" "$out" 2>&1 | tee "$out/summary.txt"
verify_pilot
cd "$out"
sha256sum commit.txt tests.txt timing.json summary.txt > audit.sha256
sha256sum -c audit.sha256
sha256sum audit.sha256
echo '=== END D3 TIMING AUDIT ==='
