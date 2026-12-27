#!/usr/bin/env bash
# Read the earlier laptop evidence and create a separate offline report.
set -euo pipefail
umask 077
export LC_ALL=C
cd "$(dirname "$0")/.."
prior=${1:?Supply the original attribution directory}
sha256sum --quiet -c SHA256SUMS
out=$(mktemp -d "$HOME/Downloads/ric-graded-assurance/evidence/wp3-plan-adapter-XXXXXX")
echo "Evidence: $out"
{
    git rev-parse HEAD
    date -u +%FT%TZ
    python3 -IB --version
    python3 -IB -c 'import cryptography; print("cryptography",cryptography.__version__)'
} | tee "$out/environment.txt"
python3 -IB experiments/test_wp3_plan_adapter.py -v 2>&1 | tee "$out/tests.txt"
echo '=== WP3 OFFLINE ADAPTER ==='
python3 -IBu experiments/wp3_plan_adapter.py --archive "$prior" --output "$out/results.json" | tee "$out/summary.txt"
cmp evidence/wp3_plan_adapter_20261227.json "$out/results.json"
cd "$out"
sha256sum environment.txt tests.txt results.json summary.txt > adapter.sha256
sha256sum -c adapter.sha256
sha256sum adapter.sha256
echo '=== END WP3 OFFLINE ADAPTER ==='
