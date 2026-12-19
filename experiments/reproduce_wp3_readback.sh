#!/usr/bin/env bash
# Read only the two named lab archives and optionally the named file pilot.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
base="${1:-$HOME/Downloads/ric-graded-assurance/evidence}"
one="$base/wp2-frozen-Bpzrlj"
two="$base/wp2-radio-87OUWY/replication-2"
printf '%s  %s\n' \
  5f112b226b7e92b3cdd8b7650b4b0d3a9140fa19bb55e3e1f7e3a8abb5919e4e experiments/wp3_readback_replay.py \
  71bf638689a780b8824792e06cb5b0ca7c17508f7ac5059f0965f4b2883645bc experiments/test_wp3_readback_replay.py \
  30442f31309864f43cb8b473b997e29e112edc8e03d333dc9f1f92b3d9d820a4 evidence/wp3_file_access_laptop_20261219.json \
  | sha256sum -c -
if [[ -n "${2:-}" ]]; then
  (
    cd "$2"
    printf '%s  %s\n' b766ecc5d5a99098375fcf392036102ea145563a20cfa47b85bd342608cc7b2d file-access.sha256 | sha256sum -c -
    sha256sum -c file-access.sha256
    printf '%s  %s\n' ed9c8cfbd8887f8b21f98cd620811edefed5d3313a406b6c9dab0c6847f154c2 report-1.json | sha256sum -c -
    cmp report-1.json report-2.json
    cmp report-1.json report-3.json
    echo 'All three file-access reports match the reconstructed report.'
  )
fi
out=$(mktemp -d "$base/wp3-readback-XXXXXX")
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
python3 -IB experiments/test_wp3_readback_replay.py -v 2>&1 | tee "$out/tests.txt"
echo '=== WP3 READBACK REPLAY ==='
cat "$out/environment.txt"
python3 -IBu experiments/wp3_readback_replay.py "$one" "$two" "$out/pairs.csv" | tee "$out/summary.txt"
cd "$out"
sha256sum environment.txt tests.txt pairs.csv summary.txt > readback.sha256
sha256sum --quiet -c readback.sha256
sha256sum readback.sha256
echo '=== END WP3 READBACK REPLAY ==='
