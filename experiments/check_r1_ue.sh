#!/usr/bin/env bash
# Single-UE lab connection check. Do not run the wrapper itself as root.
set -euo pipefail
export LC_ALL=C
umask 077
review=$(realpath -- "${1:?Supply the archived restart review directory}")
cd "$(dirname "$0")/.."
sha256sum -c - <<'PINS'
3aca4b3da9a5ca18e581bc607dd7fa81203a7bd2d7da508ca957114bc24116ce  experiments/r1_ue_check.py
d0074efa01535b0f3be6ac0b310d519ae5ee5a7a87c6ba7539c79256f5d5739c  experiments/test_r1_ue_check.py
e7bbf496140f4b32a54ce5dc186c302fb03b85ad626b81cb518c294d4dbff1e7  evidence/r1_restart_review_20261219.json
PINS
(
  cd "$review"
  printf '%s  %s\n' '33dc6e5063fb23c7b4d1c05acd16d0e3f2a491921d64dadf1110636b2303a1eb' restart-review.sha256 | sha256sum -c -
  sha256sum -c restart-review.sha256
  [[ "$(cat commit.txt)" == a754d610039900f903dd54329608f72236ee06d1 ]]
)
out=$(mktemp -d "$(dirname "$review")/r1-ue-check-XXXXXX")
printf 'Private evidence: %s\n' "$out"
git rev-parse HEAD | tee "$out/commit.txt"
python3 -IB experiments/test_r1_ue_check.py -v 2>&1 | tee "$out/tests.txt"
sudo -v
printf '\n=== R1 UE CHECK ===\n'
date -u +%FT%TZ | tee "$out/time.txt"
rc=0
python3 -IBu experiments/r1_ue_check.py 2>&1 | tee "$out/check.txt" || rc=$?
cd "$out"
sha256sum commit.txt tests.txt time.txt check.txt > ue-check.sha256
sha256sum -c ue-check.sha256
sha256sum ue-check.sha256
printf '=== END R1 UE CHECK ===\n'
exit "$rc"
