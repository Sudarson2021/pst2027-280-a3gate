#!/usr/bin/env bash
# Run only synthetic cases. No original lab evidence, Docker or network access.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
sha256sum --quiet -c SHA256SUMS
base="${1:-$HOME/Downloads/ric-graded-assurance/evidence}"
out=$(mktemp -d "$base/wp3-offline-role-XXXXXX")
echo "Private report directory: $out"
{
    git rev-parse HEAD
    date -u +%FT%TZ
    python3 -IB --version
} | tee "$out/environment.txt"
python3 -IB experiments/wp3_offline_role.py > "$out/results.json"
python3 -IB experiments/verify_wp3_offline_role.py "$out/results.json" | tee "$out/summary.txt"
(
    cd "$out"
    sha256sum environment.txt results.json summary.txt > review.sha256
    sha256sum -c review.sha256
    sha256sum review.sha256
)
