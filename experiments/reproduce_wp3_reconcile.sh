#!/usr/bin/env bash
# Local simulation only. Optional second argument checks the earlier laptop handoff.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
base="${1:-$HOME/Downloads/ric-graded-assurance/evidence}"
if [[ -n "${2:-}" ]]; then
  (
    cd "$2"
    printf '%s  %s\n' b5abb70a4a969a9760e34ac0f174b461573697a0ecf3b92aa9b1addc1ae632a7 handoff.sha256 | sha256sum -c -
    sha256sum -c handoff.sha256
  )
fi
printf '%s  %s\n' \
  6be80fe463754951e5fba3535d67d096159e42fad1794b3a5d6f41071a4bf0d6 experiments/wp3_reconcile.py \
  fe1fff930d82809e40bf93498752e9eb84fbe1bf668d00c41482802d7f7e66fc evidence/wp3_reconcile_20261219.json \
  | sha256sum -c -
out=$(mktemp -d "$base/wp3-reconcile-XXXXXX")
printf 'Private evidence: %s\n' "$out"
{
  git rev-parse HEAD
  date -u +%FT%TZ
  python3 -IB - <<'PY'
import cryptography, platform, sqlite3
print("Python", platform.python_version(), "SQLite", sqlite3.sqlite_version,
      "cryptography", cryptography.__version__)
PY
} > "$out/environment.txt"
for i in 1 2 3; do
  python3 -IB experiments/wp3_reconcile.py > "$out/report-$i.json"
  cmp "$out/report-$i.json" evidence/wp3_reconcile_20261219.json
done
cd "$out"
echo '=== WP3 RECONCILIATION ==='
cat environment.txt
python3 -IB - <<'PY' | tee summary.txt
import json
from pathlib import Path
r = json.loads(Path("report-1.json").read_text())
print("Reference reports matched 3/3")
for name, rows in r["branches"].items():
    print(name, "| steps", len(rows), "| remained UNKNOWN", sum(x["status"]=="UNKNOWN" for x in rows))
    for x in rows[-5:]:
        print(f"  {x['case']} | {x['outcome']} | {x['status']} v{x['version']} | total receipts {x['receipts']}")
print("Synthetic inputs only. Live credential isolation and radio recovery remain unverified.")
PY
sha256sum environment.txt report-*.json summary.txt > reconcile.sha256
sha256sum --quiet -c reconcile.sha256
sha256sum reconcile.sha256
echo '=== END WP3 RECONCILIATION ==='
