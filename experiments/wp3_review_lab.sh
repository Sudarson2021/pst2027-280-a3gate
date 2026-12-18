#!/usr/bin/env bash
# Private evidence remains outside the source checkout. No service changes.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
base="$HOME/Downloads/ric-graded-assurance/evidence"
prior="$base/wp7-local-AFqYSG"
out=$(mktemp -d "$base/wp3-deployment-XXXXXX")
printf 'Private evidence: %s\n' "$out"
(
  cd "$prior"
  printf '%s  %s\n' 0de8f7ad8ee21e6e711a4c3baa8820635457daf50306ef034c5e3a8586f1cb29 local.sha256 | sha256sum -c -
  sha256sum --quiet -c local.sha256
  echo "Prior laptop manifest and listed files match."
) | tee "$out/prior.txt"
git rev-parse HEAD > "$out/commit.txt"
printf '\n=== WP3 DEPLOYMENT SUMMARY ===\n'
python3 -IB experiments/wp3_deployment_review.py "$base" --local-docker --private-output "$out/private.json" | tee "$out/summary.txt"
(
  cd "$out"
  sha256sum commit.txt prior.txt private.json summary.txt > review.sha256
  sha256sum --quiet -c review.sha256
  sha256sum review.sha256
  echo '=== END WP3 DEPLOYMENT ==='
)
