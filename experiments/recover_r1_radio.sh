#!/usr/bin/env bash
# One-time recovery of the released WP2 replication session on this ZeroMQ lab.
set -euo pipefail
umask 077
export LC_ALL=C
fail() { printf '\nSTOPPED | %s\n' "$*" >&2; exit 1; }
[[ $# == 2 && "$1" == --restart-released-pair ]] || fail 'Usage: --restart-released-pair UE_CHECK_DIR'
[[ $EUID != 0 ]] || fail 'Run as the original lab user.'
check=$(realpath -- "$2")
cd "$(dirname "$0")/.."
scripts="$PWD/experiments"
sha256sum -c - <<'PINS'
3aca4b3da9a5ca18e581bc607dd7fa81203a7bd2d7da508ca957114bc24116ce  experiments/r1_ue_check.py
15883eaa8d2a09727e710dbd792b8d2d10cf91ac019bd5a15d319985f551d2d2  experiments/r1_recovery_checks.py
415ca90b6cdf1b81a3dffb8c8f1a1791b43fb2471f0608db5faac79004ac1794  experiments/test_r1_recovery.py
9d5e15659be9c1b43a8f764772d0d17742adf7861023f9eec4484b06f490c02a  evidence/r1_ue_check_20261219.json
PINS
revision=$(git rev-parse HEAD)
python3 -IB "$scripts/test_r1_recovery.py" -v
lab="$HOME/Downloads/ric-graded-assurance"
cd "$lab"
base="$lab/evidence"
old="$base/wp2-radio-87OUWY"
rep="$old/replication-2"
log=/tmp/gnb.log
gnb="$lab/platform/ocudu/build-m3-system-mbedtls228/apps/gnb/gnb"
cfg="$base/milestone_03_gnb_nia1_config_20260828T171911Z.yaml"
ue="$lab/platform/srsran4g/build-m3-zmq-mbedtls228/srsue/src/srsue"
ue_cfg="$lab/platform/oran-sc-ric/e2-agents/srsRAN/ue_zmq.conf"
for tool in tcpdump tshark ip ping nsenter docker timeout nohup pgrep ss sudo; do
  command -v "$tool" >/dev/null || fail "Missing $tool"
done
(
  cd "$check"
  echo 'de004e8337554b7e73dbe997ce21c1836cde35f52e94b0946e1a60dd5f892836  ue-check.sha256' | sha256sum -c -
  sha256sum -c ue-check.sha256
  grep -q '"outcome": "RELEASE_WITHOUT_DELIVERY"' check.txt
)
(
  cd "$rep"
  echo 'e71309ee38dc73bd548dfb3bafcacfe7b328240f6c73651c057c46de9de37ebb  review.sha256' | sha256sum -c -
  sha256sum --quiet -c review.sha256
  sha256sum --quiet -c freeze.sha256
  cd capture
  sha256sum --quiet -c capture.sha256
)
[[ "$(sed -n '2p' "$rep/capture/metadata.txt")" == "$(cat /proc/sys/kernel/random/boot_id)" ]] ||
  fail 'Boot changed. Recheck the current radio session.'
gp=$(awk '/^New gNB PID / {print $4}' "$rep/binding.txt")
up=$(awk '/^New srsUE PID / {print $4}' "$rep/binding.txt")
[[ "$gp" =~ ^[1-9][0-9]*$ && "$up" =~ ^[1-9][0-9]*$ && "$gp" != "$up" ]] || fail 'Invalid binding'
check_files() {
  printf '%s  %s\n' \
    cc660f556e64b10846a084a899bd3e116e685caf03518f960be494c502a51d72 "$gnb" \
    8a708dec728f152c558adea4d7e079104e72b22b6adb27b8287c7dce1be53f67 "$cfg" \
    9a6065e49e7da3a7ad161cd95ec37e1bedbf0af1f8b3bfe1e535b91e4a61841b "$ue" \
    6079e992bada1ac96bda00c1b3ba4749978e6b1cb5cb5dc331ae734c4fd535d8 "$ue_cfg" |
    sha256sum --quiet -c -
}
check_pid() {
  local name=$1 pid=$2 exe=$3 config=$4
  [[ "$(pgrep -x "$name" || true)" == "$pid" ]] || fail "Unexpected $name identity or count."
  [[ "$(sudo -n readlink "/proc/$pid/exe")" == "$(readlink -f "$exe")" ]] || fail "$name executable changed."
  sudo -n cat "/proc/$pid/cmdline" | tr '\0' '\n' | grep -Fx "$config" >/dev/null ||
    fail "$name configuration changed."
}
stop_one() {
  check_pid "$@"
  printf 'Requesting graceful stop of the archived %s process.\n' "$1"
  sudo -n kill -INT "$2"
  for _ in {1..30}; do
    if ! pgrep -x "$1" >/dev/null; then return 0; fi
    sleep 1
  done
  fail "$1 still running. No forced stop."
}
check_files
for service in open5gs_5gc ric_e2term ric_e2mgr python_xapp_runner; do
  [[ "$(docker inspect --format '{{.State.Running}}' "$service")" == true ]] || fail "$service unavailable."
done
bridge=$(ip -4 route get 10.0.2.10 | awk 'NR==1 {for(i=1;i<NF;i++) if($i=="dev") print $(i+1)}')
[[ "$bridge" == br-* ]] || fail 'Unexpected RIC route.'
sudo -v
check_pid gnb "$gp" "$gnb" "$cfg"
check_pid srsue "$up" "$ue" "$ue_cfg"
[[ -f "$log" && ! -L "$log" && "$(stat -c %i "$log")" == "$(cat "$old/gnb.inode")" ]] ||
  fail 'Original gNB log changed.'
out=$(mktemp -d "$base/r1-radio-XXXXXX")
echo "Private recovery evidence: $out"
printf '%s\n' "$revision" > "$out/commit.txt"
date -u +%FT%TZ > "$out/start-utc.txt"
stamp=$(stat -c '%d:%i:%s:%y' "$log")
echo '=== RECHECK BEFORE RECOVERY ==='
python3 -IBu "$scripts/r1_recovery_checks.py" before "$out" 2>&1 | tee "$out/before.txt"
[[ "$stamp" == "$(stat -c '%d:%i:%s:%y' "$log")" ]] || fail 'gNB log activity resumed.'
check_pid gnb "$gp" "$gnb" "$cfg"
stop_one srsue "$up" "$ue" "$ue_cfg"
stop_one gnb "$gp" "$gnb" "$cfg"
[[ -f "$log" && ! -L "$log" && "$(stat -c %i "$log")" == "$(cat "$old/gnb.inode")" ]] ||
  fail 'Log changed on shutdown. Preserve manually.'
sudo -n mv -nT -- "$log" "$out/previous-gnb.log"
[[ ! -e "$log" ]] || fail 'Original log still present.'
echo 'Previous log preserved. Waiting 65 seconds for association cleanup.'
sleep 65
if pgrep -x 'gnb|srsue' >/dev/null || [[ -e "$log" || -L "$log" ]]; then fail 'New session or log detected.'; fi
check_files
sudo -n timeout --signal=INT 20s tcpdump -nn -i "$bridge" -s 0 -U -w - \
  'sctp and host 10.0.2.10 and port 36421' >"$out/setup.pcap" 2>"$out/tcpdump.log" &
capture=$!
for _ in {1..30}; do
  if grep -q 'listening on' "$out/tcpdump.log"; then break; fi
  sleep 0.2
done
grep -q 'listening on' "$out/tcpdump.log" || { cat "$out/tcpdump.log"; fail 'Capture startup'; }
echo 'Starting gNB and recording E2 setup.'
sudo -n nohup "$gnb" -c "$cfg" </dev/null >"$out/gnb-console.log" 2>&1 &
wait "$capture" || [[ $? == 124 ]] || fail 'Setup capture failed.'
tail -n 3 "$out/tcpdump.log"
(cd "$out" && sha256sum commit.txt start-utc.txt before.txt setup.pcap tcpdump.log > setup.sha256)
new=$(pgrep -x gnb || true)
[[ "$new" =~ ^[1-9][0-9]*$ ]] || { tail -n 10 "$out/gnb-console.log"; fail 'Expected one new gNB.'; }
check_pid gnb "$new" "$gnb" "$cfg"
printf '%s\n' "$new" > "$out/gnb.pid"
tshark -n -2 -r "$out/setup.pcap" -T fields -e frame.number -e ip.src -e ip.dst -e _ws.col.Info >"$out/setup.tsv"
grep -Ei 'E2setup(Request|Response|Failure)' "$out/setup.tsv" || true
if grep -qi E2setupFailure "$out/setup.tsv"; then
  tshark -n -2 -r "$out/setup.pcap" -Y 'e2ap' -V >"$out/setup-detail.txt"
  grep -Ei -A 2 'Cause:|TimeToWait:' "$out/setup-detail.txt" | tail -n 14 || true
  fail 'E2 failure. No automatic retry.'
fi
response=$(awk -F '\t' '$2=="10.0.2.10" && $3=="10.0.2.1" && tolower($4) ~ /e2setupresponse/ {print $1}' "$out/setup.tsv")
[[ "$response" =~ ^[0-9]+$ ]] || fail 'No unique E2 setup response.'
tshark -n -2 -r "$out/setup.pcap" -Y "frame.number == $response" -V >"$out/response.txt"
python3 -IB "$scripts/r1_recovery_checks.py" setup "$out"
[[ -f "$log" && ! -L "$log" ]] || fail 'Fresh log missing.'
stat -c %i "$log" >"$out/gnb.inode"
if pgrep -x srsue >/dev/null; then fail 'Another UE appeared.'; fi
verify_attachment() {
  local rc=0
  python3 -IBu "$scripts/r1_recovery_checks.py" after "$out" 2>&1 | tee "$out/after.txt" || rc=$?
  cd "$out"
  sha256sum setup.sha256 setup.tsv response.txt gnb.pid gnb.inode after.txt > recovery.sha256
  sha256sum -c --quiet setup.sha256 && sha256sum -c --quiet recovery.sha256 || fail 'Manifest mismatch'
  sha256sum recovery.sha256
  if (( rc == 0 )); then
    echo '=== R1 UE DELIVERY CONFIRMED ==='
  else
    echo '=== R1 ATTACHMENT NEEDS REVIEW ==='
  fi
}
echo 'Starting srsUE. Keep this terminal open while the automatic check runs and afterwards.'
verify_attachment &
sudo -n "$ue" "$ue_cfg" 2>&1 | tee "$out/srsue.log"
