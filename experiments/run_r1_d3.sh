#!/usr/bin/env bash
# One opt-in restart of the December single-UE ZeroMQ session. Run in the free terminal.
set -euo pipefail
umask 077
export LC_ALL=C
export DOCKER_HOST=unix:///var/run/docker.sock
unset DOCKER_CONTEXT
[[ $EUID != 0 && $# == 1 && "$1" == --restart-lab-pair ]] || {
  echo 'Run as the lab user with --restart-lab-pair only for a dedicated interruption.'; exit 1;
}
cd "$(dirname "$0")/.."
base="$HOME/Downloads/ric-graded-assurance/evidence"
old="$base/r1-radio-qs3fFo"
audit="$base/r1-d3-scope-cLjo43"
rep="$base/wp2-radio-87OUWY/replication-2/capture"
for tool in docker nsenter tcpdump tshark iperf3 ip pgrep ss sha256sum timeout flock; do
  command -v "$tool" >/dev/null || { echo "Missing $tool"; exit 1; }
done
exec 9>"$old/d3.lock"
flock -n 9 || { echo "D3 already running"; exit 1; }
sha256sum -c - <<'PINS'
90127b17d63f6c025d8e6f538f6d0fde7c4ca79234be4c790931f0686dabfff1  experiments/r1_d3_pilot.py
7703ca9be6b18e56cedc4c02b68aee30fa04635c1564f79ba49007a99a33e6c5  experiments/r1_d3_measure.py
04b6cee656853c7b80cdd128d631a642e3241ffd48ecb9c344f4668428e5771b  experiments/r1_d3_writer.py
e5df0af91bee3f41a1cbdba6965e9d9b8c97146c794ac0d7bf130f0fd3923716  experiments/test_r1_d3_pilot.py
3aca4b3da9a5ca18e581bc607dd7fa81203a7bd2d7da508ca957114bc24116ce  experiments/r1_ue_check.py
15883eaa8d2a09727e710dbd792b8d2d10cf91ac019bd5a15d319985f551d2d2  experiments/r1_recovery_checks.py
5c97a51fef5de7dc25e8924ed3d4f38aa74bf7416609fbae1ff2ed83a1bfc42a  experiments/r1_restart_review.py
1c6ebf16853f938478a52b3b50d476d38c67664ca998c3e8cc4a3154b52ddefc  experiments/compare_wp2.py
21fe33f62d609d7cee10ebb8fbd39c0309ef417af95d57ddfbb9136f8509548d  evidence/r1_d3_scope_20261219.json
PINS
(
  cd "$audit"
  echo '57250b34cf3c7432b1735fb2011a0510c3e9115c0def185b458a5637c6b095a9  audit.sha256' | sha256sum -c -
  sha256sum -c audit.sha256
)
(
  cd "$old"
  echo '7ddff9c43c7adb32f7e6bbb256a9a0de94b441ef026fe99cb831353a309fcf14  recovery.sha256' | sha256sum -c -
  sha256sum -c --quiet recovery.sha256
  sha256sum -c --quiet setup.sha256
)
[[ "$(sed -n '2p' "$rep/metadata.txt")" == "$(cat /proc/sys/kernel/random/boot_id)" ]] || {
  echo 'Boot changed. Review the current session.'; exit 1;
}
[[ "$(df -Pk "$base" | awk 'NR==2{print $4}')" -gt 1500000 ]] || { echo 'Insufficient disk space'; exit 1; }
out=$(mktemp -d "$base/r1-d3-live-XXXXXX")
echo "Private evidence: $out"
git rev-parse HEAD | tee "$out/commit.txt"
mkdir "$out/readers"
cp "$base/wp2-frozen-Bpzrlj/"{review_g1,wp2}.py "$out/readers/"
(
  cd "$out"
  sha256sum -c - <<'READERS'
7ec320fb20aa5582f8188acdf822d525b1548401c3f9c3388ae2ad89ea49a3bb  readers/wp2.py
5cd706823a757c96d2aff0832e37e7662324d90d3f83544b5ca64ae605f0e774  readers/review_g1.py
READERS
)
python3 -IB experiments/test_r1_d3_pilot.py -v 2>&1 | tee "$out/tests.txt"
{
  date -u +%FT%T.%NZ
  cat /proc/sys/kernel/random/boot_id
  tshark --version
  iperf3 --version
  for unit in open5gs_5gc ric_e2term ric_e2mgr python_xapp_runner; do
    [[ "$(docker inspect --format '{{.State.Running}}' "$unit")" == true ]] || exit 1
    line=$(docker inspect --format '{{.Name}} {{.Image}}' "$unit")
    grep -Fxq "$line" "$rep/metadata.txt" || { echo "Image changed: $unit" >&2; exit 1; }
    echo "$line"
  done
} >"$out/environment.txt"
echo '=== D3 SINGLE-UE LAB PILOT ==='
echo 'The gNB and UE will restart if the fresh baseline and 20% test qualify.'
echo 'Please keep both terminals open. The continuous E2 capture takes 240 seconds.'
sudo -v
python3 -IBu experiments/r1_d3_pilot.py --restart-lab-pair "$out" 2>&1 | tee "$out/console.txt"
