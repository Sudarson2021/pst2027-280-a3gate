#!/usr/bin/env bash
# Dedicated lab only. Re-establish the released pair, then wait for the UE.
set -euo pipefail
umask 077
export LC_ALL=C DOCKER_HOST=unix:///var/run/docker.sock
unset DOCKER_CONTEXT
[[ $EUID != 0 && $# == 1 && "$1" == --recover-released-pair ]] ||
    { echo 'Run as the lab user with --recover-released-pair only for the dedicated bench.'; exit 1; }
cd "$(dirname "$0")/.."
base="$HOME/Downloads/ric-graded-assurance/evidence"
sha256sum --quiet -c SHA256SUMS
for tool in docker ip ping ss pgrep nsenter sudo tcpdump tshark timeout nohup mv kill; do
    command -v "$tool" >/dev/null || { echo "Missing $tool"; exit 1; }
done
[[ "$(df -Pk "$base" | awk 'NR==2{print $4}')" -gt 1500000 ]] ||
    { echo 'Insufficient evidence space'; exit 1; }
out=$(mktemp -d "$base/r1-d3-recovery-XXXXXX")
echo "Private evidence: $out"
{
  date -u +%FT%TZ
  cat /proc/sys/kernel/random/boot_id
  git rev-parse HEAD
  python3 -IB --version
  tcpdump --version
  tshark --version
} >"$out/environment.txt" 2>&1
python3 -IB experiments/test_r1_d3_recover.py -v 2>&1 | tee "$out/tests.txt"
echo '=== D3 RELEASED-PAIR RECOVERY ==='
echo 'This will restart the confirmed released lab pair only. Keep this terminal open.'
sudo -v
python3 -IBu experiments/r1_d3_recover.py --recover-released-pair "$out" 2>&1 | tee "$out/console.txt"
