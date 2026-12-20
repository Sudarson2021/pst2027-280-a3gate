#!/usr/bin/env bash
# Use a prepared Python environment. A previous lab archive is optional.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
lib=${1:?Provide the upstream xApps/python/lib directory}
base=${2:?Provide an existing evidence directory}
python=${D4_PYTHON:-python3}
prior=()
if [[ $# -eq 3 ]]; then prior=(--prior "$3"); elif [[ $# -ne 2 ]]; then exit 2; fi
sha256sum --quiet -c SHA256SUMS
out=$(mktemp -d "$base/r1-d4-decode-XXXXXX")
echo "Evidence: $out"
{
    git rev-parse HEAD
    date -u +%FT%TZ
    "$python" -IB --version
    "$python" -IB -c 'from importlib.metadata import version
for name in ("asn1tools","bitstruct","pyparsing","pycrate"):
    print(name,version(name))'
} | tee "$out/environment.txt"
"$python" -IB experiments/test_r1_d4_decode.py -v 2>&1 | tee "$out/tests.txt"
echo '=== D4 SECOND DECODER ==='
"$python" -IB experiments/r1_d4_decode.py "$lib" "$out/decode.json" "${prior[@]}" 2>&1 | tee "$out/summary.txt"
cmp "$out/decode.json" evidence/r1_d4_decode_20261220.json
cd "$out"
sha256sum environment.txt tests.txt decode.json summary.txt > decode.sha256
sha256sum -c decode.sha256
sha256sum decode.sha256
echo '=== END D4 SECOND DECODER ==='
