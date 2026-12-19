#!/usr/bin/env bash
# Reads the December lab records without transmitting or restarting processes.
set -euo pipefail
umask 077
export LC_ALL=C
cd "$(dirname "$0")/.."
base="$HOME/Downloads/ric-graded-assurance/evidence"
command -v tshark >/dev/null || { echo 'tshark required'; exit 1; }
sha256sum -c - <<'PINS'
b925d0c4d1bb0aa11735a9279a697b2a3193e8d298c4cb377f4a287e77efba94  experiments/r1_d3_scope.py
af619571bbe45a3844c978671be343e89cd5ff7688f77732e9d2b22f53011d11  experiments/test_r1_d3_scope.py
86ae87692f6b3fbe46b7e125a8c75c9ba7c89153e039d78519469571eac274d7  experiments/r1_loaded.py
15883eaa8d2a09727e710dbd792b8d2d10cf91ac019bd5a15d319985f551d2d2  experiments/r1_recovery_checks.py
3aca4b3da9a5ca18e581bc607dd7fa81203a7bd2d7da508ca957114bc24116ce  experiments/r1_ue_check.py
5c97a51fef5de7dc25e8924ed3d4f38aa74bf7416609fbae1ff2ed83a1bfc42a  experiments/r1_restart_review.py
1c6ebf16853f938478a52b3b50d476d38c67664ca998c3e8cc4a3154b52ddefc  experiments/compare_wp2.py
8824d22a95c5f1a107b2249b4268fa88d383c746c585a81e1db679d52a422293  experiments/r1_d3_source.json
ea6eaa427240db94ddecd06c02ce5ebb15498d4131ee7438d95ea0603ddcd88c  evidence/r1_loaded_20261219.json
PINS
out=$(mktemp -d "$base/r1-d3-scope-XXXXXX")
echo "Private evidence: $out"
git rev-parse HEAD | tee "$out/commit.txt"
python3 -IB experiments/test_r1_d3_scope.py -v 2>&1 | tee "$out/tests.txt"
echo '=== D3 CONTEXT AND BASELINE AUDIT ==='
python3 -IBu experiments/r1_d3_scope.py "$base" "$out" 2>&1 | tee "$out/summary.txt"
cd "$out"
sha256sum commit.txt tests.txt scope.json summary.txt >audit.sha256
sha256sum -c audit.sha256
sha256sum audit.sha256
echo '=== END D3 AUDIT ==='
