#!/usr/bin/env bash
# Reproduce local tests without Docker, Java, network, sudo or the radio stack.
set -euo pipefail
umask 077
cd "$(dirname "$0")/../.."
base=${1:?Pass a private evidence directory}
out=$(mktemp -d "$base/wp7-local-XXXXXX")
printf 'Private evidence: %s\n' "$out"
printf '%s  %s\n' \
  bf67a8d58bdcbf2a6beab0a74da7e9585e6b582fccca8d1e942067a8a6487f3b experiments/wp7/check_boundaries.py \
  985f962d82ade7ff1bdfa7dee4bb2afe62be120d8d1c19ca2789b8eef22104c9 experiments/wp3_release_fixture.py \
  251cae88bfc9a9b9c6d1baa5712031562f6c2abfb92b01ddeeae326f491ce948 evidence/wp7/boundaries_20261218.json \
  e71081a983c1bb6cb37c42eb4d72c292fe0c022cc0515675bea508fd5dae8a8f evidence/wp3_release_fixture_20261218.json \
  | sha256sum -c -
if [[ -n "${2:-}" ]]; then
  (
    cd "$2"
    printf '%s  %s\n' 31cad98530836311b6a4bde8102669d74557d8b4ad285167c0861b6ebfa3013f local.sha256 | sha256sum -c -
    sha256sum --quiet -c local.sha256
    echo 'Laptop TLC manifest and all listed files match.'
  ) | tee "$out/tlc-check.txt"
fi
{
  git rev-parse HEAD
  date -u +%FT%TZ
  python3 -IB -c 'import platform,sqlite3,cryptography; print("Python",platform.python_version(),"SQLite",sqlite3.sqlite_version,"cryptography",cryptography.__version__)'
} | tee "$out/environment.txt"
for i in 1 2; do
  python3 -IB experiments/wp7/check_boundaries.py > "$out/boundaries-$i.json"
  cmp "$out/boundaries-$i.json" evidence/wp7/boundaries_20261218.json
  printf 'Boundary report %s matched.\n' "$i"
done
for i in {1..10}; do
  python3 -IB experiments/wp3_release_fixture.py > "$out/receipt-$i.json"
  cmp "$out/receipt-$i.json" evidence/wp3_release_fixture_20261218.json
done
python3 -IB - "$out" <<'PY' | tee "$out/review.txt"
from pathlib import Path
import json, sys
out = Path(sys.argv[1])
report = json.loads((out / 'boundaries-1.json').read_text())
release = json.loads((out / 'receipt-1.json').read_text())
print("=== IMPLEMENTATION BOUNDARIES ===")
for name, group in report["scores"].items():
    print(f"{name:18} {group['detected']}/{report['eligible']} detected | missed {group['survivors']}")
print("=== LOCAL RECEIPTS ===")
print(f"{release['passed']}/{len(release['checks'])} cases matched across 10 executions.")
for r in release["checks"]:
    print(f"{r['case']:23} {r['observed']:27} total receipts {r['receipts_after']}")
PY
(
  cd "$out"
  sha256sum ./*.json ./*.txt > local.sha256
  sha256sum --quiet -c local.sha256
  sha256sum local.sha256
)
printf '=== END WP7 LOCAL ===\n'
