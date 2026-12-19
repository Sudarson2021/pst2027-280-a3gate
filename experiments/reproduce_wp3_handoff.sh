#!/usr/bin/env bash
# Offline reproduction only. Do not enter the radio or Docker namespaces.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
base="${1:-$HOME/Downloads/ric-graded-assurance/evidence}"
out=$(mktemp -d "$base/wp3-handoff-XXXXXX")
printf 'Private evidence: %s\n' "$out"
printf '%s  %s\n' \
  5d26d21eb5cd0f5c9975dfae40016a3dcbbbdf32b52963ebb0ffce54c164e6aa experiments/wp3_handoff.py \
  a6f577423a3ac3bdbb7d3ccd3efbd1c9b050472189a17cb1b548be44dfafdc53 evidence/wp3_handoff_20261219.json \
  | sha256sum -c -
{
  git rev-parse HEAD
  date -u +%FT%TZ
  python3 -IB - <<'PY'
import cryptography, platform, sqlite3
print("Python", platform.python_version(), "SQLite", sqlite3.sqlite_version,
      "cryptography", cryptography.__version__)
PY
} > "$out/environment.txt"
for i in {1..3}; do
  python3 -IB experiments/wp3_handoff.py > "$out/report-$i.json"
  cmp "$out/report-$i.json" evidence/wp3_handoff_20261219.json
done
cd "$out"
echo '=== WP3 HANDOFF ==='
cat environment.txt
python3 -IB - <<'PY' | tee summary.txt
import json
from pathlib import Path
r = json.loads(Path("report-1.json").read_text())
print("Matched reference reports: 3/3")
print("Steps per report:", r["passed"])
print("Scenario | Step | Outcome | State | Total local receipts")
for c in r["checks"]:
    print(" | ".join(str(c[k]) for k in ("scenario","case","observed","state","receipts")))
print("Live mediation and credential isolation remain unverified.")
PY
sha256sum environment.txt report-*.json summary.txt > handoff.sha256
sha256sum --quiet -c handoff.sha256
sha256sum handoff.sha256
echo '=== END WP3 HANDOFF ==='
