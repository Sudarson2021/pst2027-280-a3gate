#!/usr/bin/env bash
# Private offline analysis plus an optional read-only local Compose service listing.
set -euo pipefail
umask 077
export LC_ALL=C
[[ $# == 0 || ( $# == 1 && "$1" == --local-services ) ]] || exit 2
cd "$(dirname "$0")/.."
base="$HOME/Downloads/ric-graded-assurance/evidence"
sha256sum -c - <<'PINS'
63a2bf94fe36bc2db008f719c8f4919ed38c9ee85b135bd7b87ba8200a59aa44  experiments/r1_d2_control.py
07604cd61aea5d2de21d4a9040029e87d042dfbcc6ac5f31ebcfd53f0c052e1c  experiments/r1_d2_services.py
9d0fd1a2d05460a49b52fdb643955b58d60729b22596e9ee1debf408d0c35a58  experiments/test_r1_d2_control.py
e405a7bf2818f395ae22dee6af2a7f47447c0dc60efe4a5104f9098c53bfc770  experiments/wp2_persistence.py
36babb02012fb4ef95179b7303dddd3ba42eacd8fbede2fefd095e381c175369  experiments/wp2_sensitivity.py
1c6ebf16853f938478a52b3b50d476d38c67664ca998c3e8cc4a3154b52ddefc  experiments/compare_wp2.py
297090b4aae15fe77eff3de3ab6842bd37acc85c407d360796901e7acf5d38ed  experiments/wp3_deployment_review.py
2c20273bf6b21983efa5bd91ae9c3bd8f88a869f09ea63b9604986b0a01a4920  evidence/r1_d3_delivery_20261219.json
6344807870edcf156e456b9ddfb0618de4c5e0b185a4004e35fe662fd17c525a  evidence/r1_d3_timing_20261219.json
7d1830672ce52b6d377107860b36d279e8e738c8e8eb69684969d1bce41970b7  evidence/wp2_holdout_20261217.json
04ce0bd64e72af0b2721fb7ea18ad4037c87c919a82ba55c697fe6edef718b1a  evidence/wp2_replication_20261218.json
PINS
out=$(mktemp -d "$base/r1-d2-control-XXXXXX")
echo "Private evidence: $out"
git rev-parse HEAD | tee "$out/commit.txt"
python3 -IB experiments/test_r1_d2_control.py -v 2>&1 | tee "$out/tests.txt"
files=(commit.txt tests.txt pairs.csv control.json summary.txt)
if [[ ${1:-} == --local-services ]]; then
    script="$PWD/experiments/r1_d2_services.py"
    (cd "$out" && python3 -IB "$script") | tee "$out/services.txt"
    files+=(services.txt services.json)
fi
echo '=== D2 SINGLE-WRITER CONTROL ==='
python3 -IBu experiments/r1_d2_control.py "$base" "$out" 2>&1 | tee "$out/summary.txt"
cd "$out"
sha256sum "${files[@]}" > comparison.sha256
sha256sum -c comparison.sha256
sha256sum comparison.sha256
echo '=== END D2 CONTROL ==='
