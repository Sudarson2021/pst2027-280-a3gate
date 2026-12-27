#!/usr/bin/env bash
# Read the earlier laptop evidence and create a separate offline report.
set -euo pipefail
umask 077
export LC_ALL=C
cd "$(dirname "$0")/.."
prior=${1:?Supply the original D4 order directory}
sha256sum --quiet -c SHA256SUMS
out=$(mktemp -d "$HOME/Downloads/ric-graded-assurance/evidence/r1-d4-attribution-XXXXXX")
echo "Evidence: $out"
{
    git rev-parse HEAD
    date -u +%FT%TZ
    python3 -IB --version
    python3 -IB -c 'import cryptography; print("cryptography",cryptography.__version__)'
} | tee "$out/environment.txt"
python3 -IB experiments/test_r1_d4_attribution.py -v 2>&1 | tee "$out/tests.txt"
echo '=== D4 COMMAND AND OBSERVATION LINKS ==='
python3 -IBu experiments/r1_d4_attribution.py --order-archive "$prior" --wp2-base "$HOME/Downloads/ric-graded-assurance/evidence" --output "$out/results.json" | tee "$out/summary.txt"
cmp evidence/r1_d4_attribution_20261227.json "$out/results.json"
cd "$out"
sha256sum environment.txt tests.txt results.json summary.txt > attribution.sha256
sha256sum -c attribution.sha256
sha256sum attribution.sha256
echo '=== END D4 COMMAND AND OBSERVATION LINKS ==='
