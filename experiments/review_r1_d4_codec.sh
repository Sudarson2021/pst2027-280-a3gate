#!/usr/bin/env bash
# Run with a prepared Python environment. No network calls or radio access.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
lib=${1:?Provide the upstream xApps/python/lib directory}
base=${2:?Provide an existing evidence directory}
python=${D4_PYTHON:-python3}
sha256sum --quiet -c SHA256SUMS
out=$(mktemp -d "$base/r1-d4-codec-XXXXXX")
echo "Evidence: $out"
{
    git rev-parse HEAD
    date -u +%FT%TZ
    "$python" -IB --version
} | tee "$out/environment.txt"
"$python" -IB experiments/test_r1_d4_codec.py -v 2>&1 | tee "$out/tests.txt"
echo '=== D4 ASN.1 ROUND TRIP ==='
"$python" -IB experiments/r1_d4_codec.py "$lib" "$out/codec.json" 2>&1 | tee "$out/summary.txt"
cmp "$out/codec.json" evidence/r1_d4_codec_20261220.json
cd "$out"
sha256sum environment.txt tests.txt codec.json summary.txt > codec.sha256
sha256sum -c codec.sha256
sha256sum codec.sha256
echo '=== END D4 ASN.1 ROUND TRIP ==='
