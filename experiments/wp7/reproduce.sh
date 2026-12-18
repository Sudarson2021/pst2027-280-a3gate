#!/usr/bin/env bash
# Offline model after a single checksum-pinned dependency download.
set -euo pipefail
umask 077
cd "$(dirname "$0")/../.."
parent=${1:?Pass an existing private evidence directory}
for tool in python3 java sha256sum; do
  command -v "$tool" >/dev/null || { echo "Missing $tool. No model run started."; exit 1; }
done
ref=evidence/wp7/r3_pilot
(cd "$ref" && sha256sum -c manifest.sha256)
out=$(mktemp -d "$parent/wp7-tlc-XXXXXX")
printf 'Private evidence: %s\n' "$out"
if [[ -n "${TLA_JAR:-}" ]]; then
  cp -- "$TLA_JAR" "$out/tla2tools.jar"
else
  curl --fail --silent --show-error --location --proto '=https' --proto-redir '=https' \
    --retry 2 --max-time 120 -o "$out/tla2tools.jar" \
    https://github.com/tlaplus/tlaplus/releases/download/v1.7.4/tla2tools.jar
fi
printf '%s  %s\n' \
  936a262061c914694dfd669a543be24573c45d5aa0ff20a8b96b23d01e050e88 \
  "$out/tla2tools.jar" | sha256sum -c -
{
  git rev-parse HEAD
  date -u +%FT%TZ
  python3 --version
  java -version 2>&1
  uname -sm
} | tee "$out/environment.txt"
python3 -IB experiments/wp7/run_tlc.py "$out/tla2tools.jar" "$out/results" \
  --compare "$ref/summary.json" | tee "$out/review.txt"
(
  cd "$out"
  sha256sum environment.txt review.txt results/summary.json results/tlc-output.txt \
    tla2tools.jar > local.sha256
  sha256sum --quiet -c local.sha256
  sha256sum local.sha256
)
echo '=== END WP7 TLC PILOT ==='
