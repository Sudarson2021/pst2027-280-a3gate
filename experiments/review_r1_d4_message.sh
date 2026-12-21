#!/usr/bin/env bash
# Standard library only. No external compiler, radio process or network.
set -euo pipefail
umask 077
root=$(cd "$(dirname "$0")/.." && pwd)
base=$(realpath "${1:?Provide an existing output parent}")
prior=()
if [[ $# == 2 ]]; then prior=(--prior "$(realpath "$2")"); elif [[ $# != 1 ]]; then exit 2; fi
cd "$root"
sha256sum --quiet -c SHA256SUMS
out=$(mktemp -d "$base/r1-d4-message-XXXXXX")
echo "Evidence: $out"
{
    git rev-parse HEAD
    date -u +%FT%TZ
    python3 -IB --version
} | tee "$out/environment.txt"
python3 -IB experiments/test_r1_d4_message.py -v 2>&1 | tee "$out/tests.txt"
echo '=== D4 MESSAGE REFERENCE ==='
python3 -IB experiments/r1_d4_message.py "${prior[@]}" --output "$out/message.json" 2>&1 | tee "$out/summary.txt"
cmp "$out/message.json" evidence/r1_d4_message_20261221.json
cd "$out"
sha256sum environment.txt tests.txt message.json summary.txt > message.sha256
sha256sum -c message.sha256
sha256sum message.sha256
echo '=== END D4 MESSAGE REFERENCE ==='
