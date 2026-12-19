#!/usr/bin/env bash
# Linux only. No service changes. All marker files are disposable.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
if (( EUID == 0 )); then echo 'Run without sudo.'; exit 1; fi
base="${1:-$HOME/Downloads/ric-graded-assurance/evidence}"
if [[ -n "${2:-}" ]]; then
  (
    cd "$2"
    printf '%s  %s\n' f9f822aaea749db42e891e84f3e69c16a3dd77c44a685f3ba369c24d9ab37c6d inheritance.sha256 | sha256sum -c -
    sha256sum -c inheritance.sha256
  )
fi
printf '%s  %s\n' \
  5e4a610cb4843695e730b7c7c7ba5e4e39202889e26650d9afb5cab44d89a9df experiments/wp3_file_worker.c \
  0bd53844d21514e58b542df3006aa7e87417b8f02e0702f977f48c7d63564244 experiments/wp3_file_access.py \
  8bcde420ff963ed5a5eef636a208b0b388b2e1d2a800d50ba01071e49c872445 experiments/test_wp3_file_access.py \
  | sha256sum -c -
out=$(mktemp -d "$base/wp3-file-access-XXXXXX")
printf 'Private evidence: %s\n' "$out"
{
  git rev-parse HEAD
  date -u +%FT%TZ
  uname -smr
  python3 -V
} > "$out/environment.txt"
python3 -IB experiments/test_wp3_file_access.py -v 2>&1 | tee "$out/tests.txt"
echo '=== WP3 FILE ACCESS ==='
cat "$out/environment.txt"
if ! command -v cc >/dev/null; then
  echo 'INCOMPLETE: C compiler unavailable.'; exit 2
fi
cc --version | sed -n '1p' | tee "$out/compiler.txt"
if ! cc -std=c11 -Wall -Wextra -O2 experiments/wp3_file_worker.c -o "$out/worker" 2>"$out/build.log"; then
  echo 'INCOMPLETE: worker compilation failed. Keep build.log locally.'; exit 2
fi
for n in 1 2 3; do
  python3 -IB experiments/wp3_file_access.py "$out/worker" > "$out/report-$n.json"
done
cd "$out"
python3 -IB - <<'PY' | tee summary.txt
from pathlib import Path
import json
runs = [json.loads(Path(f"report-{n}.json").read_text()) for n in (1,2,3)]
equal = all(record == runs[0] for record in runs)
print("Three identical reports:", equal)
for i, r in enumerate(runs[:1] if equal else runs, 1):
    print("Report", i, "| Landlock ABI", r.get("abi", r.get("unavailable", "unknown")))
    if "error" in r:
        print("Worker or scoring error:", r["error"])
    print("Arm | reads | read denials | write opens | write-open denials | exact")
    for arm, data in r["arms"].items():
        c = data["counts"]
        print(arm, c["read_ok"], c["read_denied"], c["write_open_ok"], c["write_open_denied"], c["exact"], sep=" | ")
    if "scoped" in r["arms"]:
        for role, row in r["arms"]["scoped"]["matrix"].items():
            print(role, row)
print("Result:", runs[0]["status"] if equal else "INCONSISTENT")
print("Disposable files only. Live credential isolation remains unverified.")
PY
sha256sum environment.txt compiler.txt tests.txt build.log worker report-*.json summary.txt > file-access.sha256
sha256sum --quiet -c file-access.sha256
sha256sum file-access.sha256
echo '=== END WP3 FILE ACCESS ==='
