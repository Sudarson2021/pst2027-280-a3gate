#!/usr/bin/env bash
# Original laptop. Only the fresh audit directory receives writes.
set -euo pipefail
umask 077
export LC_ALL=C
cd "$(dirname "$0")/.."
base="$HOME/Downloads/ric-graded-assurance/evidence"
sha256sum --quiet -c SHA256SUMS
out=$(mktemp -d "$base/r1-writer-values-XXXXXX")
echo "Private evidence: $out"
{
  git rev-parse HEAD
  date -u +%FT%TZ
  python3 -IB --version
} | tee "$out/environment.txt"
python3 -IB experiments/test_r1_writer_values.py -v 2>&1 | tee "$out/tests.txt"
python3 -IB experiments/r1_writer_values.py --lab "$base" --output "$out/writer.json" | tee "$out/summary.txt"
cd "$out"
sha256sum environment.txt tests.txt writer.json summary.txt > writer.sha256
sha256sum -c writer.sha256
sha256sum writer.sha256
echo '=== END ARCHIVED WRITER REVIEW ==='
