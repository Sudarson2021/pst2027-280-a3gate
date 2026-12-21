#!/usr/bin/env bash
# Opt in only on the dedicated ZeroMQ bench. No writer or process restart.
set -euo pipefail
umask 077
export LC_ALL=C DOCKER_HOST=unix:///var/run/docker.sock
unset DOCKER_CONTEXT
[[ $EUID != 0 && $# == 1 && "$1" == --recovered-load-only ]] ||
  { echo 'Use --recovered-load-only as the normal lab user.'; exit 1; }
cd "$(dirname "$0")/.."
base="$HOME/Downloads/ric-graded-assurance/evidence"
guard="$base/r1-d3-guard-WZombg"
pilot="$base/r1-d3-live-uC9ZvD"
sha256sum --quiet -c SHA256SUMS
python3 -IB experiments/r1_d3_rehearsal.py --guard "$guard"
echo 'Guard manifest and all four files matched.'
(
  cd "$pilot"
  echo '82371f753aebae7edb967f5e3fcfafd0addc8e1ed4a57a0de3c40363a595cc6e  pilot.sha256' | sha256sum -c -
  sha256sum -c --quiet pilot.sha256
)
for tool in sudo docker nsenter tcpdump tshark iperf3 ip ping pgrep ss timeout flock; do
  command -v "$tool" >/dev/null || { echo "Missing $tool"; exit 1; }
done
exec 9<"$base"
flock -n 9 || { echo 'Another rehearsal holds the evidence directory lock.'; exit 1; }
[[ "$(df -Pk "$base" | awk 'NR==2{print $4}')" -gt 512000 ]] || { echo 'Insufficient disk space'; exit 1; }
out=$(mktemp -d "$base/r1-d3-rehearsal-XXXXXX")
echo "Private evidence: $out"
{
  git rev-parse HEAD
  date -u +%FT%TZ
  python3 -IB --version
  tcpdump --version
  iperf3 --version
  tshark --version
} >"$out/environment.txt" 2>&1
head -3 "$out/environment.txt"
{
  python3 -IB experiments/test_r1_d3_attachment.py -v &&
  python3 -IB experiments/test_r1_d3_rehearsal.py -v
} >"$out/tests.txt" 2>&1 || { cat "$out/tests.txt"; exit 1; }
cat "$out/tests.txt"
echo '=== D3 RECOVERED LOAD-ONLY REHEARSAL ==='
result=0
run() {
  if [[ "$(sed -n '2p' "$pilot/environment.txt")" != "$(cat /proc/sys/kernel/random/boot_id)" ]]; then
    echo 'STOPPED | Boot changed since the pilot. No load started.'
    return 1
  fi
  sudo -v || return 1
  python3 -IBu experiments/collect_r1_d3_rehearsal.py --recovered-load-only "$out" || return $?
}
run 2>&1 | tee "$out/summary.txt" || result=$?
if [[ $result == 0 || $result == 2 ]] && [[ -f "$out/result.json" ]]; then
  python3 -IB experiments/r1_d3_rehearsal.py --replay "$out" | tee "$out/replay.txt" || result=1
elif [[ $result == 0 ]]; then
  result=1
fi
(
  cd "$out"
  echo "$result" >exit-code.txt
  sha256sum ./* >rehearsal.sha256
  sha256sum -c --quiet rehearsal.sha256
  sha256sum rehearsal.sha256
)
echo '=== END D3 LOAD-ONLY REHEARSAL ==='
exit "$result"
