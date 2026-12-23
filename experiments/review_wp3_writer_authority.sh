#!/usr/bin/env bash
# Original laptop archives plus optional read-only local role checks.
set -euo pipefail
umask 077
export LC_ALL=C
cd "$(dirname "$0")/.."
[[ $# == 0 || ( $# == 1 && "$1" == --local-roles ) ]] || exit 2
base="$HOME/Downloads/ric-graded-assurance/evidence"
prior="$base/wp3-byte-handoff-z1eFoY"
py=${D4_PYTHON:-python3}
sha256sum --quiet -c SHA256SUMS
command -v tshark
out=$(mktemp -d "$base/wp3-authority-XXXXXX")
echo "Private evidence: $out"
{
    git rev-parse HEAD
    date -u +%FT%TZ
    "$py" -IB --version
    "$py" -IB -c 'from importlib.metadata import version; print("pycrate",version("pycrate"))'
    tshark --version | sed -n '1p'
} | tee "$out/environment.txt"
{
    "$py" -IB experiments/test_wp3_writer_authority.py -v
    "$py" -IB experiments/test_wp3_writer_authority.py --synthetic
} 2>&1 | tee "$out/tests.txt"
echo '=== ORIGINAL HANDOFF AND ARCHIVED CONTROL REVIEW ==='
"$py" -IBu experiments/wp3_writer_authority.py --handoff "$prior" --archives "$base" \
    --output "$out/archives.json" | tee "$out/summary.txt"
files=(environment.txt tests.txt archives.json summary.txt)
if (( $# )); then
    echo '=== CURRENT SERVICE ROLE SAMPLES ==='
    "$py" -IB experiments/wp3_service_roles.py --local-roles "$out/roles.json"
    files+=(roles.json)
fi
cd "$out"
sha256sum "${files[@]}" > authority.sha256
sha256sum -c authority.sha256
sha256sum authority.sha256
echo '=== END WP3 WRITER REVIEW ==='
