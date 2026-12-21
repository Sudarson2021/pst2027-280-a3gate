#!/usr/bin/env bash
# Use a prepared D4 Python environment. Read only the existing lab archives.
set -euo pipefail
umask 077
export LC_ALL=C
cd "$(dirname "$0")/.."
lab="$HOME/Downloads/ric-graded-assurance"
base="$lab/evidence"
lib="$lab/platform/oran-sc-ric/xApps/python/lib"
py=${D4_PYTHON:-python3}
sha256sum --quiet -c SHA256SUMS
command -v tshark
out=$(mktemp -d "$base/r1-control-fields-XXXXXX")
echo "Private evidence: $out"
{
  git rev-parse HEAD
  date -u +%FT%TZ
  "$py" -IB --version
  "$py" -IB -c 'from importlib.metadata import version
for name in ("pycrate","asn1tools","bitstruct","pyparsing"):
    print(name,version(name))'
  tshark --version | sed -n "1p"
} | tee "$out/environment.txt"
{
  "$py" -IB experiments/test_r1_control_frames.py -v
  "$py" -IB experiments/test_r1_control_fields.py -v
  "$py" -IB experiments/test_r1_control_fields.py --example "$lib"
} 2>&1 | tee "$out/tests.txt"
echo '=== ARCHIVED CONTROL FIELDS ==='
"$py" -IBu experiments/r1_control_fields.py --lab "$base" "$lib" "$out/fields.json" 2>&1 |
  tee "$out/summary.txt"
(
  cd "$out"
  sha256sum environment.txt tests.txt fields.json summary.txt > fields.sha256
  sha256sum -c fields.sha256
  sha256sum fields.sha256
)
