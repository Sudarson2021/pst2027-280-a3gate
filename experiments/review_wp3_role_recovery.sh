#!/usr/bin/env bash
# Supply the original A/B directory and its independently retained review.sha256 digest.
set -euo pipefail
umask 077
[[ $# == 2 && -d "$1" && ! -L "$1" ]] || { echo 'Expected A/B directory and manifest digest'; exit 2; }
prior=$(realpath -- "$1")
cd "$(dirname "$0")/.."
sha256sum --quiet -c SHA256SUMS
out=$(mktemp -d "$(dirname "$prior")/wp3-role-recovery-XXXXXX")
echo "Private report directory: $out"
{
    git rev-parse HEAD
    date -u +%FT%TZ
    python3 -IB --version
} | tee "$out/environment.txt"
python3 -IB experiments/test_wp3_role_recovery.py -v 2>&1 | tee "$out/tests.txt"
python3 -IB experiments/wp3_role_recovery.py --archive "$prior" --pin "$2" \
    --output "$out/results.json" | tee "$out/summary.txt"
(
    cd "$out"
    sha256sum environment.txt tests.txt results.json summary.txt > review.sha256
    sha256sum -c review.sha256
    sha256sum review.sha256
)
