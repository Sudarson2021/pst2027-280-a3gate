#!/usr/bin/env bash
# Offline test with disposable worker processes and temporary SQLite files.
set -euo pipefail
umask 077
export LC_ALL=C
cd "$(dirname "$0")/.."
[[ $# == 1 && -d "$1" ]] || exit 2
sha256sum --quiet -c SHA256SUMS
out=$(mktemp -d "$HOME/Downloads/ric-graded-assurance/evidence/wp3-receipt-recovery-XXXXXX")
echo "Evidence: $out"
{
    git rev-parse HEAD
    date -u +%FT%TZ
    python3 -IB --version
    python3 -IB -c 'import sqlite3, cryptography; print("SQLite",sqlite3.sqlite_version,"cryptography",cryptography.__version__)'
} | tee "$out/environment.txt"
python3 -IB experiments/test_wp3_receipt_recovery.py -v 2>&1 | tee "$out/tests.txt"
echo '=== WP3 RECEIPT RECOVERY ==='
python3 -IBu experiments/wp3_receipt_recovery.py --archive "$1" --output "$out/results.json" | tee "$out/summary.txt"
cmp evidence/wp3_receipt_recovery_20261227.json "$out/results.json"
cd "$out"
sha256sum environment.txt tests.txt results.json summary.txt > recovery.sha256
sha256sum -c recovery.sha256
sha256sum recovery.sha256
echo '=== END WP3 RECEIPT RECOVERY ==='
