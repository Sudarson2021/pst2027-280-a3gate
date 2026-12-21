#!/usr/bin/env bash
# Replay the archived field comparison and optionally verify the original laptop files.
set -euo pipefail
umask 077
root=$(cd "$(dirname "$0")/.." && pwd)
base=$(realpath "${1:?Provide an existing evidence parent}")
python=${D4_PYTHON:-python3}
prior=()
if [[ $# == 2 ]]; then prior=(--prior "$(realpath "$2")"); elif [[ $# != 1 ]]; then exit 2; fi
cd "$root"
sha256sum --quiet -c SHA256SUMS
out=$(mktemp -d "$base/r1-d4-integer-XXXXXX")
echo "Evidence: $out"
{
    git rev-parse HEAD
    date -u +%FT%TZ
    "$python" -IB --version
    "$python" -IB -c 'from importlib.metadata import version
for name in ("asn1tools","bitstruct","pyparsing","pycrate"):
    print(name,version(name))'
} | tee "$out/environment.txt"
"$python" -IB experiments/test_r1_d4_integer.py -v 2>&1 | tee "$out/tests.txt"
echo '=== D4 INTEGER REFERENCE ==='
"$python" -IB experiments/r1_d4_integer.py --codecs "${prior[@]}" 2>&1 | tee "$out/summary.txt"
sha256sum evidence/r1_d4_integer_20261221.json > "$out/reference.sha256"
cd "$out"
sha256sum environment.txt tests.txt summary.txt reference.sha256 > integer.sha256
sha256sum -c integer.sha256
sha256sum integer.sha256
echo '=== END D4 INTEGER REFERENCE ==='
