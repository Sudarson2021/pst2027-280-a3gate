#!/usr/bin/env bash
# Reuse existing D5 and WP3 records. Only the new private directory receives output.
set -euo pipefail
umask 077
export LC_ALL=C
cd "$(dirname "$0")/.."
base="$HOME/Downloads/ric-graded-assurance/evidence"
sha256sum --quiet -c SHA256SUMS
out=$(mktemp -d "$base/wp3-guard-decisions-XXXXXX")
echo "Private evidence: $out"
{
  git rev-parse HEAD
  date -u +%FT%TZ
  python3 -IB - <<'PY'
import cryptography, platform, sqlite3
print("Python",platform.python_version(),"SQLite",sqlite3.sqlite_version,"cryptography",cryptography.__version__)
PY
} | tee "$out/environment.txt"
python3 -IB experiments/test_wp3_guard_decisions.py -v 2>&1 | tee "$out/tests.txt"
python3 -IB experiments/wp3_guard_decisions.py --lab "$base" --output "$out/decisions.json" | tee "$out/summary.txt"
cmp "$out/decisions.json" evidence/wp3_guard_decisions_20261222.json
cd "$out"
sha256sum environment.txt tests.txt decisions.json summary.txt > decisions.sha256
sha256sum -c decisions.sha256
sha256sum decisions.sha256
echo '=== END WP3 GUARD COMPARISON ==='
