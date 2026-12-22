#!/usr/bin/env bash
# Run an offline comparison in a prepared Python environment. No radio or network access.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
lib=${1:?Provide the pinned xApps/python/lib directory}
base=${2:?Provide an existing evidence directory}
python=${D4_PYTHON:-python3}
sha256sum --quiet -c SHA256SUMS
out=$(mktemp -d "$base/r1-d4-trace-XXXXXX")
echo "Evidence: $out"
{
  git rev-parse HEAD
  date -u +%FT%TZ
  "$python" -IB - <<'PY'
import platform, sqlite3
from importlib.metadata import version
print("Python", platform.python_version(), "SQLite", sqlite3.sqlite_version)
for name in ("cryptography", "asn1tools", "bitstruct", "pyparsing"):
    print(name, version(name))
PY
} | tee "$out/environment.txt"
"$python" -IB experiments/test_r1_d4_trace.py -v 2>&1 | tee "$out/tests.txt"
echo '=== D4 APPROVAL AND ENCODING ==='
"$python" -IB experiments/r1_d4_trace.py --lib "$lib" --output "$out/trace.json" | tee "$out/summary.txt"
cmp "$out/trace.json" evidence/r1_d4_trace_20261222.json
cd "$out"
sha256sum environment.txt tests.txt trace.json summary.txt > trace.sha256
sha256sum -c trace.sha256
sha256sum trace.sha256
echo '=== END D4 APPROVAL AND ENCODING ==='
