#!/usr/bin/env bash
# Archived evidence and local status only. No packet capture, radio changes or quota requests.
set -euo pipefail
umask 077
export LC_ALL=C
base=$(realpath -- "${1:?Supply the lab evidence root}")
coverage=$(realpath -- "${2:?Supply the coverage directory}")
cd "$(dirname "$0")/.."
sha256sum -c - <<'PINS'
5c97a51fef5de7dc25e8924ed3d4f38aa74bf7416609fbae1ff2ed83a1bfc42a  experiments/r1_restart_review.py
272f75533fc55c80fd83714bf834318f0aef40de81b7036bafac26e44a8a60c4  experiments/test_r1_restart_review.py
1c6ebf16853f938478a52b3b50d476d38c67664ca998c3e8cc4a3154b52ddefc  experiments/compare_wp2.py
d7ae4703273a125f17782fd434b2eebce38deb6698c6c55d967cb0c131e68a9f  evidence/wp2_coverage_20261219.json
7d1830672ce52b6d377107860b36d279e8e738c8e8eb69684969d1bce41970b7  evidence/wp2_holdout_20261217.json
04ce0bd64e72af0b2721fb7ea18ad4037c87c919a82ba55c697fe6edef718b1a  evidence/wp2_replication_20261218.json
8121f31e0c40f3ad3f6e1f4ce42329e16f74d8e1746ffc1d5c1a5c8e81dbb878  evidence/wp3_bindings_20261218.json
PINS
out=$(mktemp -d "$base/r1-restart-review-XXXXXX")
printf 'Private evidence: %s\n' "$out"
git rev-parse HEAD | tee "$out/commit.txt"
python3 -IB experiments/test_r1_restart_review.py -v 2>&1 | tee "$out/tests.txt"
printf '\n=== R1 RESTART REVIEW ===\n'
python3 -IBu experiments/r1_restart_review.py "$base" "$coverage" 2>&1 | tee "$out/summary.txt"
{
  printf '\n=== CURRENT LAB STATUS ===\n'
  date -u +%FT%TZ
  for process in gnb srsue; do
    printf '%s process count: ' "$process"
    pgrep -cx "$process" || true
  done
  for service in open5gs_5gc ric_e2term ric_e2mgr python_xapp_runner; do
    printf '%s ' "$service"
    timeout 5s docker inspect --format '{{.State.Status}}' "$service" 2>/dev/null || echo unavailable
  done
  if associations=$(ss -H -n -a -A sctp 2>/dev/null); then
    printf '%s\n' "$associations" | awk '/ESTAB/ && /10\.0\.2\.10:36421/ {e2++}
      /ESTAB/ && /10\.53\.1\.2:38412/ {amf++}
      END {print "Established E2",e2+0,"AMF",amf+0}'
  else
    echo "SCTP status unavailable"
  fi
  if [[ -r /tmp/gnb.log ]]; then
    stat -c 'Local gNB log last modified %y' /tmp/gnb.log
    tail -c 4194304 /tmp/gnb.log | awk '
      /UEContextSetupResponse/ {event="setup"}
      /UEContextRelease|F1 UE context removed/ {event="release"}
      END {print "Last context event in final 4 MiB", event ? event : "unseen"}'
  else
    echo "Local gNB log unavailable"
  fi
  df -Pk "$base" | awk 'NR==2 {print "Available space KiB",$4}'
  echo "Status alone cannot confirm UE attachment or authorise a trial."
} | tee "$out/status.txt"
cd "$out"
sha256sum commit.txt tests.txt summary.txt status.txt > restart-review.sha256
sha256sum -c restart-review.sha256
sha256sum restart-review.sha256
printf '=== END R1 RESTART REVIEW ===\n'
