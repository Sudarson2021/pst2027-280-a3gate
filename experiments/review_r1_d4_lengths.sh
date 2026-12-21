#!/usr/bin/env bash
# Reuse a trusted, locally built standalone codec. No service or network calls.
set -euo pipefail
umask 077
root=$(cd "$(dirname "$0")/.." && pwd)
lib=$(realpath "${1:?Provide xApps/python/lib}")
prior=$(realpath "${2:?Provide the trusted output directory of review_r1_d4_native.sh}")
base=$(realpath "${3:?Provide an existing output parent}")
python=${D4_PYTHON:-python3}
cd "$root"
sha256sum --quiet -c SHA256SUMS
if [[ $# == 4 && $4 == --original-laptop ]]; then
    pin=$("$python" -IB -c 'import json
print(json.load(open("evidence/r1_d4_native_laptop_20261221.json"))["reported_manifest_sha256"])')
    (cd "$prior" && printf '%s  native.sha256\n' "$pin" | sha256sum -c -)
elif [[ $# != 3 ]]; then
    exit 2
fi
(
    cd "$prior"
    sha256sum environment.txt tests.txt build.log native native.json summary.txt | cmp - native.sha256
    sha256sum -c native.sha256
)
cmp "$prior/native.json" evidence/r1_d4_native_20261220.json
out=$(mktemp -d "$base/r1-d4-lengths-XXXXXX")
echo "Evidence: $out"
{
    git rev-parse HEAD
    date -u +%FT%TZ
    "$python" -IB --version
    (cd "$prior" && sha256sum native.sha256)
} | tee "$out/environment.txt"
"$python" -IB experiments/test_r1_d4_lengths.py -v 2>&1 | tee "$out/tests.txt"
echo '=== D4 QUOTA INTEGER LENGTHS ==='
"$python" -IB experiments/r1_d4_lengths.py "$lib" "$prior/native" "$out/lengths.json" 2>&1 | tee "$out/summary.txt"
cmp "$out/lengths.json" evidence/r1_d4_lengths_20261221.json
cd "$out"
sha256sum environment.txt tests.txt lengths.json summary.txt > lengths.sha256
sha256sum -c lengths.sha256
sha256sum lengths.sha256
echo '=== END D4 QUOTA INTEGER LENGTHS ==='
