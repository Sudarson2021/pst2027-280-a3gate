#!/usr/bin/env bash
# Only recorded files. No running stack is required.
set -euo pipefail
umask 077
export LC_ALL=C
cd "$(dirname "$0")/.."
base="$HOME/Downloads/ric-graded-assurance/evidence"
prior="$base/wp3-authority-AeyD5a"
sha256sum --quiet -c SHA256SUMS
command -v tshark
out=$(mktemp -d "$base/wp3-transport-XXXXXX")
echo "Private evidence: $out"
{
  git rev-parse HEAD
  date -u +%FT%TZ
  python3 -IB --version
  tshark --version | sed -n '1p'
} | tee "$out/environment.txt"
python3 -IB experiments/test_wp3_transport_scope.py -v 2>&1 | tee "$out/tests.txt"
echo '=== WP3 ARCHIVED TRANSPORT COMPARISON ==='
python3 -IBu experiments/wp3_transport_scope.py --authority "$prior" \
  --archives "$base" --output "$out/transport.json" | tee "$out/summary.txt"
cd "$out"
sha256sum environment.txt tests.txt transport.json summary.txt > transport.sha256
sha256sum -c transport.sha256
sha256sum transport.sha256
echo '=== END WP3 TRANSPORT COMPARISON ==='
