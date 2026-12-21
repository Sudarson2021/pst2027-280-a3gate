#!/usr/bin/env bash
# Replay only. The original pilot and D4 archive are read-only inputs.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
pilot=$(realpath "${1:?Provide original D3 pilot}")
message=$(realpath "${2:?Provide original D4 message replay}")
base=$(dirname "$pilot")
sha256sum --quiet -c SHA256SUMS
check_original() (
    cd "$pilot"
    printf '%s  pilot.sha256\n' '82371f753aebae7edb967f5e3fcfafd0addc8e1ed4a57a0de3c40363a595cc6e' | sha256sum -c -
    sha256sum --quiet -c pilot.sha256
)
check_original
cmp experiments/wp2_frozen/wp2.py "$pilot/readers/wp2.py"
cmp experiments/wp1/review_g1.py "$pilot/readers/review_g1.py"
out=$(mktemp -d "$base/r1-d3-guard-XXXXXX")
echo "Evidence: $out"
{
    git rev-parse HEAD
    date -u +%FT%TZ
    python3 -IB --version
} | tee "$out/environment.txt"
python3 -IB experiments/test_r1_d3_guard.py -v 2>&1 | tee "$out/tests.txt"
echo '=== D3 ARCHIVED SOURCE COVERAGE ==='
python3 -IB experiments/r1_d3_guard.py --pilot "$pilot" --message "$message" \
    --output "$out/guard.json" 2>&1 | tee "$out/summary.txt"
check_original
cd "$out"
sha256sum environment.txt tests.txt guard.json summary.txt > guard.sha256
sha256sum -c guard.sha256
sha256sum guard.sha256
echo '=== END D3 ARCHIVED SOURCE COVERAGE ==='
