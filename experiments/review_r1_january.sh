#!/usr/bin/env bash
# Original laptop only. Read archived files and save a new local audit.
set -euo pipefail
umask 077
export LC_ALL=C
cd "$(dirname "$0")/.."
base="$HOME/Downloads/ric-graded-assurance/evidence"
sha256sum --quiet -c SHA256SUMS
out=$(mktemp -d "$base/r1-january-XXXXXX")
echo "Private evidence: $out"
{
  git rev-parse HEAD
  date -u +%FT%TZ
  python3 -IB -c 'import platform,cryptography; print("Python",platform.python_version(),"cryptography",cryptography.__version__)'
} | tee "$out/environment.txt"
python3 -IB experiments/test_r1_january_review.py -v 2>&1 | tee "$out/tests.txt"
python3 -IB experiments/r1_january_review.py --lab "$base" --output "$out/review.json" | tee "$out/summary.txt"
cmp "$out/review.json" evidence/r1_january_review_20261222.json
cd "$out"
sha256sum environment.txt tests.txt review.json summary.txt > january.sha256
sha256sum -c january.sha256
sha256sum january.sha256
echo '=== END JANUARY EVIDENCE REVIEW ==='
