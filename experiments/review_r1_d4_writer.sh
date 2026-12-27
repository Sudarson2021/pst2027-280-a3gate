#!/usr/bin/env bash
# Recheck the saved schedules, log comparisons and pinned source. No live writer.
set -euo pipefail
umask 077
export LC_ALL=C
cd "$(dirname "$0")/.."
sha256sum --quiet -c SHA256SUMS
lab="$HOME/Downloads/ric-graded-assurance"
out=$(mktemp -d "$lab/evidence/r1-d4-writer-XXXXXX")
echo "Evidence: $out"
{
    git rev-parse HEAD
    date -u +%FT%TZ
    python3 -IB --version
    python3 -IB -c 'import cryptography; print("cryptography",cryptography.__version__)'
} | tee "$out/environment.txt"
python3 -IB experiments/test_r1_d4_writer_review.py -v 2>&1 | tee "$out/tests.txt"
echo '=== D4 SCHEDULE AND APPROVAL REVIEW ==='
python3 -IBu experiments/r1_d4_writer_review.py --lab "$lab" --output "$out/results.json" | tee "$out/summary.txt"
cmp evidence/r1_d4_writer_review_20261227.json "$out/results.json"
cd "$out"
sha256sum environment.txt tests.txt results.json summary.txt > writer-review.sha256
sha256sum -c writer-review.sha256
sha256sum writer-review.sha256
echo '=== END D4 SCHEDULE AND APPROVAL REVIEW ==='
