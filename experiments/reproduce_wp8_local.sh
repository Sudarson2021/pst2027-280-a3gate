#!/usr/bin/env bash
# Usage: bash experiments/reproduce_wp8_local.sh EVIDENCE_BASE [ORIGINAL_AUDIT]
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
base="${1:?Supply a private evidence directory}"
sha256sum -c - <<'PINS'
003f49afa6864654a506048ff3de840b540ecbd9cae2056e1fa6106150e8f697  experiments/wp8_local_timing.py
50fe968c43c925da39848c11befb484f61a64f3b8016fcdfb6fb560a4f723dee  experiments/test_wp8_local_timing.py
b16db8d0109a6c8a8f2d7faa00ed1c5dbdb7da2beaf1ce11caae280f13b934a0  evidence/wp8/local_development_20261219.csv
7dc71c9acff113a97433c4022798e23580cb136e7934c5c2d3c84889b086fbbd  evidence/wp8/local_development_20261219.json
PINS
out=$(mktemp -d "$base/wp8-local-XXXXXX")
echo "Private evidence: $out"
{
  git rev-parse HEAD
  printf 'Evidence filesystem '
  findmnt -n -o FSTYPE --target "$out"
} | tee "$out/commit.txt"
python3 -IB experiments/test_wp8_local_timing.py -v 2>&1 | tee "$out/tests.txt"
mkdir "$out/run"
python3 -IBu experiments/wp8_local_timing.py "$out/run" "${@:2}" | tee "$out/summary.txt"
python3 -IB experiments/test_wp8_local_timing.py --check "$out/run" | tee "$out/check.txt"
cd "$out"
sha256sum commit.txt tests.txt run/samples.csv run/timing.json summary.txt check.txt > local-timing.sha256
sha256sum -c local-timing.sha256
sha256sum local-timing.sha256
echo '=== END WP8 LOCAL TIMING ==='
