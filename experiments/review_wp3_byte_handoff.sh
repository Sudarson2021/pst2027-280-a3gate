#!/usr/bin/env bash
# Recording only. Existing Python environment, temporary databases, no network or lab services.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
base=${1:?Provide an existing output directory}
python=${D4_PYTHON:-python3}
if (( $# > 2 )); then
    echo "Usage: $0 output-parent [xApps/python/lib]" >&2
    exit 2
fi
sha256sum --quiet -c SHA256SUMS
out=$(mktemp -d "$base/wp3-byte-handoff-XXXXXX")
echo "Evidence: $out"
{
    git rev-parse HEAD
    date -u +%FT%TZ
    "$python" -IB - "$#" <<'PY'
import platform, sqlite3, sys
from importlib.metadata import version
print("Python", platform.python_version(), "SQLite", sqlite3.sqlite_version)
print("cryptography", version("cryptography"))
if sys.argv[1] == "2":
    for name in ("asn1tools", "bitstruct", "pyparsing"):
        print(name, version(name))
PY
} | tee "$out/environment.txt"
"$python" -IB experiments/test_wp3_byte_handoff.py -v 2>&1 | tee "$out/tests.txt"
{
    "$python" -IB experiments/wp3_byte_handoff.py --output "$out/handoff.json"
    cmp "$out/handoff.json" evidence/wp3_byte_handoff_20261222.json
    if (( $# == 2 )); then
        "$python" -IB experiments/wp3_byte_handoff.py --lib "$2" --output "$out/encoder.json"
        cmp "$out/handoff.json" "$out/encoder.json"
        echo 'Pinned encoder and fixed reconstruction matched byte for byte.'
    fi
} | tee "$out/summary.txt"
cd "$out"
files=(environment.txt tests.txt handoff.json)
if (( $# == 2 )); then files+=(encoder.json); fi
sha256sum "${files[@]}" summary.txt > handoff.sha256
sha256sum -c handoff.sha256
sha256sum handoff.sha256
echo '=== END WP3 BYTE HANDOFF ==='
