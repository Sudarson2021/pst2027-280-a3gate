#!/usr/bin/env bash
# First argument is an absolute evidence base. Optionally supply the original local run.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
base="${1:?Supply the evidence base}"
sha256sum -c - <<'PINS'
52bfd90823c72402ec0cbafa8e643bbc1dbcc653d7cbec9db898339217dce897  experiments/wp8_graph.py
7494cfdcf544f1fc0b6bb5150860d95afb8d640eb2fc30f6fd0817808b2236f9  experiments/test_wp8_graph.py
003f49afa6864654a506048ff3de840b540ecbd9cae2056e1fa6106150e8f697  experiments/wp8_local_timing.py
50fe968c43c925da39848c11befb484f61a64f3b8016fcdfb6fb560a4f723dee  experiments/test_wp8_local_timing.py
4eaa08c3e2688184f483fc035350af080545dc04a54745208eab8e136fea2caa  evidence/wp8/local_laptop_20261219.json
PINS
out=$(mktemp -d "$base/wp8-graph-XXXXXX")
echo "Private evidence: $out"
git rev-parse HEAD | tee "$out/commit.txt"
{
  if [[ -n "${2:-}" ]]; then
    python3 -IB experiments/test_wp8_graph.py --local "$2"
  else
    echo "Private local timing comparison omitted."
  fi
  python3 -IB experiments/test_wp8_graph.py --review evidence/wp8/graph_development
} | tee "$out/previous.txt"
python3 -IB experiments/test_wp8_graph.py -v 2>&1 | tee "$out/tests.txt"
mkdir "$out/run"
python3 -IBu experiments/wp8_graph.py "$out/run" | tee "$out/summary.txt"
python3 -IB experiments/test_wp8_graph.py --review "$out/run" | tee "$out/check.txt"
cd "$out"
sha256sum commit.txt previous.txt tests.txt run/graph.csv run/graph.json summary.txt check.txt > graph.sha256
sha256sum -c graph.sha256
sha256sum graph.sha256
echo '=== END WP8 GRAPH TIMING ==='
