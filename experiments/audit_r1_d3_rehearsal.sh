#!/usr/bin/env bash
# Closed rehearsal and source files only. No sudo, radio or traffic.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
lab="$HOME/Downloads/ric-graded-assurance"
input="$lab/evidence/r1-d3-rehearsal-6O3zKG"
sha256sum --quiet -c SHA256SUMS
(
  cd "$input"
  echo '23684f304fc0605f6f0fc92f2abb9ffa2edc83a8cfc6c5bbac31633811a26574  rehearsal.sha256' | sha256sum -c -
  sha256sum --quiet -c rehearsal.sha256
)
out=$(mktemp -d "$lab/evidence/r1-d3-archive-XXXXXX")
echo "Private evidence: $out"
{
  git rev-parse HEAD
  date -u +%FT%TZ
  python3 -IB --version
} | tee "$out/environment.txt"
python3 -IB experiments/test_audit_r1_d3_rehearsal.py -v 2>&1 | tee "$out/tests.txt"
python3 -IBu experiments/audit_r1_d3_rehearsal.py \
  --ocudu "$lab/platform/ocudu" --archive "$input" | tee "$out/summary.txt"
(
  cd "$out"
  sha256sum environment.txt tests.txt summary.txt > audit.sha256
  sha256sum -c audit.sha256
  sha256sum audit.sha256
)
