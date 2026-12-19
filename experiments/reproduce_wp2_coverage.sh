#!/usr/bin/env bash
set -euo pipefail
umask 077
source_dir=$(realpath -- "${1:?Supply the original persistence directory}")
cd "$(dirname "$0")/.."
sha256sum -c - <<'PINS'
9ced35c56840970a427b01c9b8dc4d26093b10f42b69bd12c7fad6a5ab5c7c63  experiments/audit_wp2_coverage.py
8c747567b5d0123c9c25e924fdee860521b6a9f6aeec20db89fb30b4083270cb  experiments/test_audit_wp2_coverage.py
049ede4596f47eb4a5a3dad1b4a790603af2b875cff4e0e3e556ddd697b55339  experiments/wp3_bindings.py
367c011edb7407c1b3cfb5f9845fac05dbec6ffe56383a4f2bc1f6cbbae2625b  evidence/wp2_persistence_20261219.json
04ce0bd64e72af0b2721fb7ea18ad4037c87c919a82ba55c697fe6edef718b1a  evidence/wp2_replication_20261218.json
8121f31e0c40f3ad3f6e1f4ce42329e16f74d8e1746ffc1d5c1a5c8e81dbb878  evidence/wp3_bindings_20261218.json
PINS
out=$(mktemp -d "$(dirname "$source_dir")/wp2-coverage-XXXXXX")
printf 'Private evidence: %s\n' "$out"
git rev-parse HEAD | tee "$out/commit.txt"
python3 -IB experiments/test_audit_wp2_coverage.py -v 2>&1 | tee "$out/tests.txt"
printf '\n=== WP2 COVERAGE AUDIT ===\n'
python3 -IBu experiments/audit_wp2_coverage.py "$source_dir" "$out/commands.csv" \
  2>&1 | tee "$out/summary.txt"
printf '\n=== SEPARATE WP3 SYNTHETIC REGRESSION ===\n'
python3 -IB experiments/wp3_bindings.py > "$out/bindings.json"
python3 -IB - "$out/bindings.json" <<'PY' | tee "$out/checks.txt"
import json, sys
from pathlib import Path
fresh = json.loads(Path(sys.argv[1]).read_text())
original = json.loads(Path("evidence/wp3_bindings_20261218.json").read_text())
for field in ("scope", "script_sha256", "checks", "passed", "total"):
    if fresh[field] != original[field]:
        raise SystemExit("Approval regression mismatch in " + field)
print("Python", fresh["python"], "cryptography", fresh["cryptography"])
for r in fresh["checks"]:
    print(r["case"], r["control"], r["observed"])
print(f"{fresh['passed']}/{fresh['total']} synthetic approval checks matched.")
PY
cd "$out"
sha256sum commit.txt tests.txt commands.csv summary.txt bindings.json checks.txt > coverage.sha256
sha256sum -c coverage.sha256
sha256sum coverage.sha256
printf '=== END COVERAGE AUDIT ===\n'
