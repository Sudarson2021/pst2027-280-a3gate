#!/usr/bin/env bash
# Read only the named archives. Write a fresh directory outside the repository.
set -euo pipefail
umask 077
export LC_ALL=C
cd "$(dirname "$0")/.."
base="$HOME/Downloads/ric-graded-assurance/evidence"
sha256sum --quiet -c SHA256SUMS
out=$(mktemp -d "$base/r1-paired-effects-XXXXXX")
echo "Private evidence: $out"
{
  git rev-parse HEAD
  date -u +%FT%TZ
  python3 -IB --version
} | tee "$out/environment.txt"
python3 -IB experiments/test_r1_paired_effects.py -v 2>&1 | tee "$out/tests.txt"
python3 -IBu experiments/r1_paired_effects.py --lab "$base" "$out/paired.csv" | tee "$out/summary.txt"
python3 -IB experiments/r1_paired_effects.py --table "$out/paired.csv" > "$out/check.txt"
(
  cd "$out"
  sha256sum environment.txt tests.txt paired.csv summary.txt check.txt > paired.sha256
  sha256sum -c paired.sha256
  sha256sum paired.sha256
  echo '=== DERIVED COUNTS ONLY ==='
  cat paired.csv
  echo '=== END PAIRED EFFECTS ==='
)
