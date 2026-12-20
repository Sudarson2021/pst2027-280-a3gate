#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
lab="$HOME/Downloads/ric-graded-assurance"
base="$lab/evidence"
prior="$base/r1-d4-local-yRBJQj"
sha256sum -c - <<'PINS'
667f345ab166d6c7bf9743cbac688db1b172e40e53dbed79f363d26bba5aeb57  experiments/r1_d4_prepack.py
c8b413255c6eee25ef376335b5b3c1248198a4ae6f65eeae7bb1ce5eae013010  experiments/test_r1_d4_prepack.py
8824d22a95c5f1a107b2249b4268fa88d383c746c585a81e1db679d52a422293  experiments/r1_d3_source.json
6cba66ddb1137d5916d44a27a3607589dffe54e074b22359f5c0cc4326cd6f81  evidence/r1_d4_local_20261220.json
3dd252b138e6390802cc9ab40e41aaf18e74d526ed0e043417ec534240500293  evidence/r1_d4_local_laptop_20261220.json
4c68ecb3462cda5891fd5a2cd86fa3abcabe6cf6f8afe404b6dfb72ec6baea3f  evidence/r1_d4_prepack_20261220.json
PINS
(
    cd "$prior"
    echo '8028bbc24c3e6db63cfa5a0be925c0abc75ebc9c10df5b4ce17b25691b222440  local.sha256' | sha256sum -c -
    sha256sum -c local.sha256
)
cmp "$prior/results.json" evidence/r1_d4_local_20261220.json
out=$(mktemp -d "$base/r1-d4-prepack-XXXXXX")
echo "Private evidence: $out"
{
    git rev-parse HEAD
    date -u +%FT%TZ
    python3 -IB --version
    echo "D4 laptop manifest and local reference matched."
} | tee "$out/environment.txt"
python3 -IB experiments/test_r1_d4_prepack.py -v 2>&1 | tee "$out/tests.txt"
echo '=== D4 BEFORE PACKING ==='
python3 -IB experiments/r1_d4_prepack.py "$lab/platform" "$prior/results.json" "$out/report.json" 2>&1 | tee "$out/summary.txt"
cmp "$out/report.json" evidence/r1_d4_prepack_20261220.json
echo "Pre-packing reference matched."
cd "$out"
sha256sum environment.txt tests.txt report.json summary.txt > prepack.sha256
sha256sum -c prepack.sha256
sha256sum prepack.sha256
echo '=== END D4 BEFORE PACKING ==='
