#!/usr/bin/env bash
# Original laptop only. Read archived WP2 inputs and write a new private export.
set -euo pipefail
umask 077
export LC_ALL=C
cd "$(dirname "$0")/.."
base="$HOME/Downloads/ric-graded-assurance/evidence"
sha256sum --quiet -c SHA256SUMS
out=$(mktemp -d "$base/r1-d5-guard-XXXXXX")
echo "Private evidence: $out"
{
  git rev-parse HEAD
  date -u +%FT%TZ
  python3 -IB --version
} | tee "$out/environment.txt"
python3 -IB experiments/test_r1_d5_guard.py -v 2>&1 | tee "$out/tests.txt"
python3 -IB experiments/r1_d5_guard.py --lab "$base" "$out/bins.csv" | tee "$out/summary.txt"
python3 -IB experiments/r1_d5_guard.py --table "$out/bins.csv" > "$out/replay.txt"
tail -n 5 "$out/summary.txt" | cmp - <(tail -n 5 "$out/replay.txt")
echo 'Derived table reproduced both comparisons.'
cd "$out"
sha256sum environment.txt tests.txt bins.csv summary.txt replay.txt > guard.sha256
sha256sum -c guard.sha256
sha256sum guard.sha256
echo '=== END D5 GUARD REVIEW ==='
