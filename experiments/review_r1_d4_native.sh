#!/usr/bin/env bash
# Standalone source build and synthetic codec check. No live services.
set -euo pipefail
umask 077
root=$(cd "$(dirname "$0")/.." && pwd)
lib=$(realpath "${1:?Provide xApps/python/lib}")
src=$(realpath "${2:?Provide the OCUDU source directory}")
base=$(realpath "${3:?Provide an existing output parent}")
python=${D4_PYTHON:-python3}
prior=()
if [[ $# -eq 4 ]]; then prior=(--prior "$(realpath "$4")"); elif [[ $# -ne 3 ]]; then exit 2; fi
cd "$root"
sha256sum --quiet -c SHA256SUMS
pins="$root/experiments/r1_d4_native_sources.sha256"
(cd "$src" && sha256sum -c "$pins")
out=$(mktemp -d "$base/r1-d4-native-XXXXXX")
echo "Evidence: $out"
{
    git rev-parse HEAD
    date -u +%FT%TZ
    "$python" -IB --version
    g++ -dumpfullversion
    "$python" -IB -c 'from importlib.metadata import version
for name in ("asn1tools","bitstruct","pyparsing","pycrate"):
    print(name,version(name))'
} | tee "$out/environment.txt"
"$python" -IB experiments/test_r1_d4_native.py -v 2>&1 | tee "$out/tests.txt"
echo "Building standalone C++17 codec in the evidence directory."
(
    cd "$src"
    files=()
    while read -r hash file; do
        case "$file" in *.cpp|*.cc) files+=("$file");; esac
    done < "$pins"
    [[ ${#files[@]} == 11 ]]
    g++ -std=c++17 -O0 -ffunction-sections -fdata-sections -pthread \
        -Iinclude -Iexternal/fmt/include -Iexternal -Ilib/ocudulog \
        -Iinclude/ocudu/ocudulog -Iinclude/ocudu/ocudulog/formatters \
        "$root/experiments/r1_d4_native.cpp" "${files[@]}" -Wl,--gc-sections -o "$out/native"
) 2>&1 | tee "$out/build.log"
echo '=== D4 NATIVE CODEC ==='
"$python" -IB experiments/r1_d4_native.py "$lib" "$out/native" "$out/native.json" "${prior[@]}" 2>&1 | tee "$out/summary.txt"
cmp "$out/native.json" evidence/r1_d4_native_20261220.json
cd "$out"
sha256sum environment.txt tests.txt build.log native native.json summary.txt > native.sha256
sha256sum -c native.sha256
sha256sum native.sha256
echo '=== END D4 NATIVE CODEC ==='
