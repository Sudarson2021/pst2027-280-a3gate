#!/usr/bin/env bash
# Offline comparison only. No device, Docker access, capture or control.
set -euo pipefail
umask 077
export LC_ALL=C
cd "$(dirname "$0")/.."
base="$HOME/Downloads/ric-graded-assurance/evidence"
sha256sum --quiet -c SHA256SUMS
command -v tshark
out=$(mktemp -d "$base/r1-control-frames-XXXXXX")
echo "Private evidence: $out"
{
  git rev-parse HEAD
  date -u +%FT%TZ
  python3 -IB --version
  tshark --version
} >"$out/environment.txt" 2>&1
head -4 "$out/environment.txt"
python3 -IB experiments/test_r1_control_frames.py -v 2>&1 | tee "$out/tests.txt"
python3 -IB experiments/r1_d3_archive_record.py --audit "$base/r1-d3-archive-glEAYP" | tee "$out/previous.txt"
python3 -IBu experiments/r1_control_frames.py --archives "$base" --output "$out/report.json" |
  tee "$out/summary.txt"
(
  cd "$out"
  sha256sum environment.txt tests.txt previous.txt report.json summary.txt > frames.sha256
  sha256sum -c frames.sha256
  sha256sum frames.sha256
)
