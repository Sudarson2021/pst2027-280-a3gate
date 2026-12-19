#!/usr/bin/env bash
# Recheck the recovered December lab. Only --load adds 8 s of reverse UDP.
set -euo pipefail
umask 077
export LC_ALL=C
stop() { echo "STOP | $*" >&2; exit 1; }
[[ $EUID -ne 0 && $# == 1 && ( "$1" == --ping || "$1" == --load ) ]] ||
  stop 'Run as the lab user with --ping or --load'
cd "$(dirname "$0")/.."
scripts="$PWD/experiments"
base="$HOME/Downloads/ric-graded-assurance/evidence"
sha256sum -c - <<'PINS'
3aca4b3da9a5ca18e581bc607dd7fa81203a7bd2d7da508ca957114bc24116ce  experiments/r1_ue_check.py
86ae87692f6b3fbe46b7e125a8c75c9ba7c89153e039d78519469571eac274d7  experiments/r1_loaded.py
f632ad9ebdde59edc0b5bdbb030e1fa717adfd608c37bdad00225df8f8772c37  experiments/test_r1_loaded.py
PINS
log=/tmp/gnb.log
[[ -f "$log" && ! -L "$log" ]] || stop 'No regular gNB log'
gp=$(pgrep -x gnb || true)
up=$(pgrep -x srsue || true)
[[ "$gp" =~ ^[1-9][0-9]*$ && "$up" =~ ^[1-9][0-9]*$ ]] || stop 'Expected one gNB and one srsUE. Leave sessions unchanged.'
inode=$(stat -c %i "$log")
matched=()
for dir in "$base"/r1-radio-??????; do
  [[ -f "$dir/recovery.sha256" && -f "$dir/gnb.pid" && -f "$dir/gnb.inode" ]] || continue
  if [[ "$(cat "$dir/gnb.pid")" == "$gp" && "$(cat "$dir/gnb.inode")" == "$inode" ]]; then
    matched+=("$dir")
  fi
done
[[ ${#matched[@]} == 1 ]] || stop 'Expected one recovery matching the active gNB and log'
recovery=${matched[0]}
echo "Recovery: $recovery"
(
  cd "$recovery"
  sha256sum -c --quiet recovery.sha256
  sha256sum -c --quiet setup.sha256
  grep -q 'UE delivery observed with matching PCI 1' after.txt || stop 'Unconfirmed prior mapping'
  sha256sum recovery.sha256
)
out=$(mktemp -d "$base/r1-check-XXXXXX")
echo "Private evidence: $out"
git rev-parse HEAD >"$out/commit.txt"
cd "$out"
date -u +%FT%TZ >time.txt
(cd "$recovery" && sha256sum recovery.sha256) >prior.txt
guard() {
  [[ "$(pgrep -x gnb)" == "$gp" && "$(pgrep -x srsue)" == "$up" &&
     ! -L "$log" && "$(stat -c %i "$log")" == "$inode" ]] || stop 'Radio process or log changed'
  if grep -q 'Received RRC Release' "$recovery/srsue.log"; then stop 'Session released'; fi
}
sudo -v
guard
echo '=== R1 DELIVERY RECHECK ==='
rc=0
python3 -IBu "$scripts/r1_ue_check.py" 2>&1 | tee probe.txt || rc=$?
sha256sum commit.txt time.txt prior.txt probe.txt >ping.sha256
sha256sum ping.sha256
[[ $rc == 0 ]] && grep -q '"outcome": "DELIVERY_OBSERVED"' probe.txt || stop 'Delivery unconfirmed'
guard
if [[ "$1" == --ping ]]; then echo '=== RECHECK PASSED ==='; exit 0; fi

echo '=== R1 LOADED BASELINE ==='
python3 -IB "$scripts/test_r1_loaded.py" -v 2>&1 | tee tests.txt
mkdir readers
cp "$base/wp2-frozen-Bpzrlj/"{review_g1,wp2}.py readers/
sha256sum -c - <<'PINS'
7ec320fb20aa5582f8188acdf822d525b1548401c3f9c3388ae2ad89ea49a3bb  readers/wp2.py
5cd706823a757c96d2aff0832e37e7662324d90d3f83544b5ca64ae605f0e774  readers/review_g1.py
PINS
for tool in iperf3 tcpdump tshark; do command -v "$tool" >/dev/null || stop "Missing $tool"; done
pid=$(docker inspect --format '{{.State.Pid}}' open5gs_5gc)
[[ "$pid" =~ ^[0-9]+$ && "$pid" -gt 1 ]] || stop 'Core unavailable'
core=(sudo -n timeout --kill-after=2s --signal=INT 16s nsenter -t "$pid" -n)
ue=(sudo -n timeout --kill-after=2s --signal=INT 16s ip netns exec ue1)
filter='udp and src host 10.45.1.1 and dst host 10.45.1.2 and src port 5209'
offset=$(stat -c %s "$log")
"${core[@]}" tcpdump -j host -nn -i ogstun -s 96 -U -w - "$filter" >source.pcap 2>source.log &
sp=$!
"${ue[@]}" tcpdump -j host -nn -i tun_srsue -s 96 -U -w - "$filter" >ue.pcap 2>ue.log &
rp=$!
"${core[@]}" iperf3 -4 -s -1 -B 10.45.1.1 -p 5209 --forceflush >server.log 2>&1 &
server=$!
for _ in {1..25}; do
  if grep -q 'listening on' source.log && grep -q 'listening on' ue.log && grep -q 'listening on' server.log; then break; fi
  sleep 0.2
done
for f in source.log ue.log server.log; do grep -q 'listening on' "$f" || { tail "$f"; stop 'Listener failed'; }; done
guard
echo 'Sending 35 Mbit/s downlink for eight seconds. Waiting for both captures.'
"${ue[@]}" iperf3 -4 -c 10.45.1.1 -B 10.45.1.2 -p 5209 -R -u -b 35M -l 1200 -t 8 -i 0.1 >client.log 2>&1 ||
  { tail client.log; stop 'Traffic test failed'; }
wait "$server" || stop 'Server failed'
for job in "$sp" "$rp"; do
  wait "$job" || [[ $? == 124 ]] || stop 'Capture failed'
done
guard
[[ "$(docker inspect --format '{{.State.Pid}}' open5gs_5gc)" == "$pid" ]] || stop 'Core changed'
tail -c "+$((offset+1))" "$log" >du.log
if grep -Eq 'UEContextRelease|UEContextSetupResponse|F1 UE context removed' du.log; then stop 'UE context changed'; fi
for kind in source ue; do
  grep -qx '0 packets dropped by kernel' "$kind.log" || stop "Check $kind capture drops"
  tshark -n -r "$kind.pcap" -Y 'udp.length == 1208' -T fields -E header=y \
    -e frame.time_epoch -e udp.srcport -e udp.dstport -e udp.length >"$kind.tsv"
done
rc=0
python3 -IB "$scripts/r1_loaded.py" "$out" 2>review.log | tee result.json || rc=$?
cat review.log
sha256sum ping.sha256 tests.txt readers/*.py ./*.pcap ./*.log ./*.tsv result.json >loaded.sha256
sha256sum -c --quiet loaded.sha256
sha256sum loaded.sha256
echo 'No quota requests. D3 remains open.'
exit "$rc"
