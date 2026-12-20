#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
base="$HOME/Downloads/ric-graded-assurance/evidence"
d2="$base/r1-d2-control-08tXrZ"
wp3="$base/wp3-readback-t2SX0d"
sha256sum -c - <<'PINS'
e1b2f0d2202928c1c00f560c6cb52f5baf442717431b29dece874db74358adb4  experiments/r1_d2_attribution.py
77e530102f44984c265a592d0d3005622979d8fb4907d9a7b1d229e305f537b0  experiments/test_r1_d2_attribution.py
e9c96eefef37bf88ad597b4f45e94628bdca2400c07e322b441195b840bf993f  evidence/r1_d2_control_20261219.json
2adbf9111a87e89287fe4f3a1466387fd03faf6062651232885f4f120a67db13  evidence/wp3_readback_laptop_20261219.json
04ce0bd64e72af0b2721fb7ea18ad4037c87c919a82ba55c697fe6edef718b1a  evidence/wp2_replication_20261218.json
95e71ab358ea04edd47bab6553f3749f79df567ad53a74d7d0d702257e9ffe12  evidence/r1_d2_attribution_fixture_20261219.json
PINS
(cd "$d2"
 echo '131f26b06b782d29a467e35d7ae9446a1de619bb9bc675a5c0567d9538ffe4db  comparison.sha256' | sha256sum -c -
 sha256sum -c comparison.sha256)
(cd "$wp3"
 echo '68dc2f5a11c87c3bfe9d12e5e2138a4417e5b9a32ad4e9502e8f683b1c9f512b  readback.sha256' | sha256sum -c -
 sha256sum -c readback.sha256)
out=$(mktemp -d "$base/r1-d2-attribution-XXXXXX")
echo "Private evidence: $out"
git rev-parse HEAD | tee "$out/commit.txt"
python3 -IB experiments/test_r1_d2_attribution.py -v 2>&1 | tee "$out/tests.txt"
echo '=== D2 PAIRED AUDIT ==='
python3 -IBu experiments/r1_d2_attribution.py "$d2" "$wp3" "$out" 2>&1 | tee "$out/summary.txt"
cd "$out"
sha256sum commit.txt tests.txt report.json summary.txt > attribution.sha256
sha256sum -c attribution.sha256
sha256sum attribution.sha256
echo '=== END D2 ATTRIBUTION ==='
