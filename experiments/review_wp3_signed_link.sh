#!/usr/bin/env bash
# Offline synthetic run only. Never opens a radio, service or packet capture.
set -euo pipefail
umask 077
export LC_ALL=C
cd "$(dirname "$0")/.."
[[ $# == 0 ]] || exit 2
sha256sum --quiet -c SHA256SUMS
base="$HOME/Downloads/ric-graded-assurance/evidence"
out=$(mktemp -d "$base/wp3-signed-link-XXXXXX")
echo "Evidence: $out"
{
  git rev-parse HEAD
  date -u +%FT%TZ
  python3 -IB --version
  python3 -IB -c 'import sqlite3, cryptography; print("SQLite",sqlite3.sqlite_version,"cryptography",cryptography.__version__)'
} | tee "$out/environment.txt"
python3 -IB experiments/test_wp3_signed_link.py -v 2>&1 | tee "$out/tests.txt"
echo '=== WP3 SIGNED LOCAL RECEIPTS ==='
python3 -IB experiments/wp3_signed_link.py --output "$out/run" | tee "$out/summary.txt"
cmp "$out/run/results.json" evidence/wp3_signed_link_20261227/results.json
python3 -IB experiments/wp3_signed_link.py --verify "$out/run" | tee "$out/verification.txt"
cd "$out"
sha256sum environment.txt tests.txt run/public_keys.json run/proofs.json run/results.json \
    summary.txt verification.txt > signed-link.sha256
sha256sum -c signed-link.sha256
sha256sum signed-link.sha256
echo '=== END WP3 SIGNED LOCAL RECEIPTS ==='
