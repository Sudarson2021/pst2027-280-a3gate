#!/usr/bin/env bash
# No Docker, radio, network, administrative access or actual credential inputs.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
base="${1:-$HOME/Downloads/ric-graded-assurance/evidence}"
if [[ -n "${2:-}" ]]; then
  (
    cd "$2"
    printf '%s  %s\n' 92aae0840a1a0d9263da301e5d017bc917e6f9313f4feb003e41c7e96d5a7823 reconcile.sha256 | sha256sum -c -
    sha256sum -c reconcile.sha256
  )
fi
printf '%s  %s\n' \
  1c630ce872865511b1ed2378a269698a923266cd8fdada72f2c2871d8bae09f2 experiments/wp3_inheritance.py \
  a924ca9ba57943ab519698e0f22750dec75bbba05ba063ba28653c14cbd3080c experiments/test_wp3_inheritance.py \
  91915ee3de809ef853f53ab7f51858a7d82161f0992a9c0167c16b229f2dc647 evidence/wp3_inheritance_20261219.json \
  | sha256sum -c -
out=$(mktemp -d "$base/wp3-inheritance-XXXXXX")
printf 'Private evidence: %s\n' "$out"
{
  git rev-parse HEAD
  date -u +%FT%TZ
  uname -smr
  python3 -V
} > "$out/environment.txt"
python3 -IB experiments/test_wp3_inheritance.py -v 2>&1 | tee "$out/tests.txt"
for i in 1 2 3; do
  python3 -IB experiments/wp3_inheritance.py > "$out/report-$i.json"
  cmp "$out/report-$i.json" evidence/wp3_inheritance_20261219.json
done
cd "$out"
echo '=== WP3 INHERITANCE ==='
cat environment.txt
python3 -IB - <<'PY' | tee summary.txt
import json
from pathlib import Path
r = json.loads(Path("report-1.json").read_text())
print("Matched reports 3/3")
print("Arm | proven | closed | extra | missing")
for arm, data in r["arms"].items():
    c = data["counts"]
    print(arm, c["proofs"], c["closed"], c["extra"], c["missing"], sep=" | ")
print("Scoped grants")
for role, row in r["arms"]["scoped"]["matrix"].items():
    print(role, "->", ", ".join(k for k,v in zip(r["columns"], row) if v=="proof") or "none")
print("Synthetic handles only. Live isolation unverified.")
PY
sha256sum environment.txt tests.txt report-*.json summary.txt > inheritance.sha256
sha256sum --quiet -c inheritance.sha256
sha256sum inheritance.sha256
echo '=== END WP3 INHERITANCE ==='
