#!/usr/bin/env bash
# Confirm the stop and check current delivery only on the original replacement pair.
set -euo pipefail
umask 077
export LC_ALL=C DOCKER_HOST=unix:///var/run/docker.sock
unset DOCKER_CONTEXT
[[ $EUID != 0 && $# == 1 && "$1" == --probe ]] ||
    { echo "Run as the lab user with --probe"; exit 1; }
cd "$(dirname "$0")/.."
base="$HOME/Downloads/ric-graded-assurance/evidence"
sha256sum --quiet -c SHA256SUMS
exec 9<"$base"
flock -n 9 || { echo 'Another rehearsal or session check is active. Wait for it to finish.'; exit 1; }
python3 -IB experiments/r1_d3_session.py --check-stop
out=$(mktemp -d "$base/r1-d3-session-XXXXXX")
echo "Private evidence: $out"
{
  git rev-parse HEAD
  date -u +%FT%TZ
  python3 -IB --version
} | tee "$out/environment.txt"
python3 -IB experiments/test_r1_d3_session.py -v 2>&1 | tee "$out/tests.txt"
echo '=== D3 SESSION REVIEW ==='
sudo -v
python3 -IBu experiments/r1_d3_session.py --probe "$out/session.json" 2>&1 | tee "$out/summary.txt"
(
  cd "$out"
  sha256sum environment.txt tests.txt session.json summary.txt >session.sha256
  sha256sum -c session.sha256
  sha256sum session.sha256
)
echo '=== END D3 SESSION REVIEW ==='
