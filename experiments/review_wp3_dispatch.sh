#!/usr/bin/env bash
# Only existing lab records and local Docker metadata are read. Reports stay outside Git.
set -euo pipefail
umask 077
export LC_ALL=C
lab="$HOME/Downloads/ric-graded-assurance"
[[ $# == 1 && -d "$1" ]] || { echo 'Supply the previous WP3 deployment review directory.'; exit 2; }
prior=$(realpath -- "$1")
cd "$(dirname "$0")/.."
sha256sum --quiet -c SHA256SUMS
out=$(mktemp -d "$lab/evidence/wp3-dispatch-review-XXXXXX")
(
  git rev-parse HEAD
  date -u +%FT%TZ
  python3 -IB --version
  python3 -IB experiments/test_wp3_dispatch_review.py -v
) > "$out/tests.txt" 2>&1 || { echo "Local checks failed. See $out/tests.txt"; exit 1; }
echo "Private report directory: $out"
echo '=== DISPATCH REVIEW ==='
head -3 "$out/tests.txt"
python3 -IBu experiments/wp3_dispatch_review.py --lab "$lab" --previous "$prior" \
    --output "$out/private.json" 2>"$out/diagnostics.txt" | tee "$out/summary.txt" || {
    echo 'Reader failed. Keep the private diagnostics on this laptop.'; exit 1; }
cd "$out"
sha256sum tests.txt summary.txt private.json diagnostics.txt > review.sha256
sha256sum --quiet -c review.sha256
sha256sum review.sha256
echo '=== END DISPATCH REVIEW ==='
