#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
base=${1:?Supply the evidence root}
audit=${2:?Supply the private WP8 threshold audit directory}
first="$base/wp2-frozen-Bpzrlj"
second="$base/wp2-radio-87OUWY/replication-2"
sha256sum -c - <<'PINS'
e405a7bf2818f395ae22dee6af2a7f47447c0dc60efe4a5104f9098c53bfc770  experiments/wp2_persistence.py
7b091aa11aef139b49f5a69c7c8e45eb99823aa11898394ddae42d242880afa3  experiments/test_wp2_persistence.py
1c6ebf16853f938478a52b3b50d476d38c67664ca998c3e8cc4a3154b52ddefc  experiments/compare_wp2.py
36babb02012fb4ef95179b7303dddd3ba42eacd8fbede2fefd095e381c175369  experiments/wp2_sensitivity.py
7d1830672ce52b6d377107860b36d279e8e738c8e8eb69684969d1bce41970b7  evidence/wp2_holdout_20261217.json
04ce0bd64e72af0b2721fb7ea18ad4037c87c919a82ba55c697fe6edef718b1a  evidence/wp2_replication_20261218.json
1d11c774fbaad5d7202c2d7cde261a331e99e0db072e9951a8f098f84b347561  evidence/wp8/graph_thresholds_20261219.json
PINS
out=$(mktemp -d "$base/wp2-persistence-XXXXXX")
printf 'Private evidence: %s\n' "$out"
git rev-parse HEAD | tee "$out/commit.txt"
python3 -IB experiments/test_wp2_persistence.py -v 2>&1 | tee "$out/tests.txt"
printf '\n=== WP2 PERSISTENCE ===\n'
python3 -IBu experiments/wp2_persistence.py "$first" "$second" "$audit" "$out/windows.csv" \
  2>&1 | tee "$out/summary.txt"
cd "$out"
sha256sum commit.txt tests.txt windows.csv summary.txt > persistence.sha256
sha256sum -c persistence.sha256
sha256sum persistence.sha256
printf '=== END WP2 PERSISTENCE ===\n'
