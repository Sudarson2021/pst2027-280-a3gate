# WP7 bounded protocol pilot

The [TLA+ source](../experiments/wp7/A3Gate.tla) and [base configuration](../experiments/wp7/A3Gate.cfg) describe a proposed release contract. The WP3 SQLite fixture stops at local reservation. It does not implement the separate release and outcome paths checked here.

## Reproduction

Run from a clean checkout on Linux with Java, Python 3 and curl. The reference used OpenJDK 21, Python 3.12.16 and the [v1.7.4 tools archive](https://github.com/tlaplus/tlaplus/releases/download/v1.7.4/tla2tools.jar) reporting TLC 2.19, revision 5a47802. The wrapper verifies the archive SHA-256 before executing it. For an offline run set TLA_JAR to the absolute path of that jar. Use a private evidence directory outside the repository.

```bash
bash experiments/wp7/reproduce.sh "$HOME/Downloads/ric-graded-assurance/evidence"
```

The [runner](../experiments/wp7/run_tlc.py) records the exact configuration, exit code and full combined output for each search. It checks the result and expected invariant by name. An arbitrary Java or parsing error fails the run. The comparison requires identical input hashes, counts, depths, violated invariants and action names. It excludes runtime and machine metadata. Keep a differing trace for investigation even if only the traversal order changed.

## Scope and assumptions

- Two competing runs each have a pre-issued grant for cell 1, a distinct nonce and quota 20 or 35. Each reservation choice offers the bound input or a single change to run, target, quota, approver or graph validity. Target 2 is a substitution value. Only one cell has state.
- The clock ranges over 0–3. Grant expiry ticks are 2 and 3, and evidence validity ends at ticks 3 and 2 respectively. Upper bounds are exclusive. These logical ticks have no mapping to milliseconds. Either registry version can advance once from 0 to 1, invalidating the outstanding grants. The model does not reissue them.
- A durable atomic reservation enters PENDING. The held owner may send once after rechecking versions and validity. No other reservation can start while the operation is active. ACK preserves PENDING. A qualified observation can resolve it. Timeout or process restart leaves UNKNOWN and consumes the nonce. The clock and ledger survive restart. Checked recovery abstracts fresh trusted reconciliation and resolution of outstanding effects into one action.
- Physical alignment and registered state are separate. Dispatch makes the effect outstanding. Apply aligns it, and an external change can break alignment without a registry update. A mismatch observation demotes the target. Trusted observation qualification, recovery, signatures, policy decisions and event validation are abstractions. The model omits delayed packets after recovery, torn writes, concurrent registry corruption, fresh grant issuance and a separately ageing read-back lease.
- P1 checks unused reservation and exact run, target, quota, versions, expiry and ledger history. P2 separates planner and approver. P3 uses a graph-validity flag, evidence age and run/target matching. P4 tracks prior sends plus invalidation. P5 checks that a send originated in VERIFIED. Three auxiliary invariants check durable history, PENDING and reservation ownership. The history and fault fields record observations without granting authority.

## Results and interpretation

The [summary](../evidence/wp7/r3_pilot/summary.json) and [complete output](../evidence/wp7/r3_pilot/tlc-output.txt) cover 15 single-worker breadth-first searches. The [manifest](../evidence/wp7/r3_pilot/manifest.sha256) covers both files. The full search generated 9,873 states, found 2,112 distinct states, reached TLC depth 16 and ended with an empty queue. Wall time was 1,250 ms including JVM startup. These are safety checks with deadlock reporting disabled, since the fixed grants can expire. No progress or unbounded correctness claim follows.

The 11 selected model changes each produced the specified violation. Counterexample length counts transitions, excluding the initial state. The first failing trace can be shorter than the depth explored. Failure runs stop early. Their state counts are partial. These model changes do not define the implementation mutation denominator.

| Change | First violated invariant | Transitions |
|---|---|---:|
| NoBinding | P1 | 2 |
| NoSeparation | P2 | 2 |
| NoGraph | P3 | 2 |
| NoPolicyFence | P1 | 3 |
| NoVersionFence | P1 | 3 |
| NoExpiryFence | P1 | 4 |
| NoAgeFence | P3 | 4 |
| NoNonce | P1 | 4 |
| NoView | P5 | 4 |
| ForgetLedger | Durable | 2 |
| TrustAck | Pending | 3 |

Three extra searches deliberately test stronger or negated properties and are excluded from the 11.

1. **BlindWindow.** Reserve, Drift, Dispatch violates NoGap with the full rules. The dispatch can rely on an unchanged registry while the outside world has changed. This is a model witness only. It contains no E2 ACK and supplies no live R1 divergence or latency estimate.
2. **TwoRuns.** Both owners can send in six transitions with a qualified observation between reservations. This rules out a monitor that simply never dispatches.
3. **DoubleSend.** With nonce reuse allowed, checking P4 alone reaches two sends by one owner in six transitions. The ordinary NoNonce run stops earlier at a repeated reservation after restart and checked recovery. The raw trace records the owners.

The [laptop replication](../evidence/wp7/r3_laptop_20261218.json) matched all 15 searches. The [Python mutation study](wp7-mutation-plan.md) and [local recording tests](wp3-release-audit.md) are separate. The delay between external change and observer demotion still requires live measurement. The full R3 evaluation remains open.
