# R3 implementation pilot · boundary mutation plan

The subject is the [WP3 offline Python fixture](../experiments/wp3_monitor.py) at `db415ef`, SHA-256 `c76e5b03ee6d356d4053b37dbbd052ed93deff0080b94f6a35695591a40d7b3b`. This pilot concerns comparisons in the synthetic implementation. It is separate from the 11 TLA+ model variants, radio measurements and deployment audit.

## Eligibility fixed before execution

Enumerate every ordering comparison in verify, validate and reserve. Split chained tests into individual comparison operators in source order. Toggle strict versus inclusive at one site per execution, leaving the operands, test code and other comparisons unchanged. Apply each change only in memory. The pinned input contains exactly ten sites. No survivors or suspected equivalents are removed. Abort on source drift, an unrecognised site, an incomplete run or an unexpected exception. A crash, digest mismatch or timeout is never a detection.

| Site | Subject | Original admissible bound |
|---|---|---|
| M01, M02 | ASCII string length | 1 through 96 inclusive |
| M03, M04 | Integer value | 0 through 2^53 − 1 inclusive |
| M05, M06 | Evidence age | 0 through 100 inclusive |
| M07, M08 | Reservation time | At or after issue and strictly before expiry |
| M09 | Capability lifetime | At most 50 ticks |
| M10 | State validity | Strictly before lease end |

Equality, membership, identity, logical connectives, SQL, signature operations and control flow are outside this operator family. A score here cannot establish overall implementation or adapter coverage.

## Scoring

1. Check the original monitor against all expected outputs, including the two archived reports. Use the 38 integrated checks and the 32 Full decisions from the paired pilot as separate existing suites. They overlap. The other seven arms do not run as subjects.
2. For each site record case IDs and observed outcomes. The primary criterion is a changed allow/block decision or incorrect persistent state. Report a different reason or rejection stage alone as diagnostic. Preserve the existing integrated suite's execution order and state dependencies. Count a site once even if it changes later outcomes.
3. Report each existing suite and their union before adding the [26 boundary probes](../experiments/wp7/boundary_cases.csv). Report the probe suite and augmented union separately. These probes are designed with the operator sites in view. They are regression checks without a claim of held-out generalisation.
4. Use schema checks for run length and observed rate, validation for evidence age, and fresh SQLite state per reservation probe. Signed times use a synthetic clock at tick 1000. Offsets are relative to the named edge. The lifetime probe uses a fixture-issued signed duration while holding reservation time fixed. Check both target rows and the nonce ledger after every reservation probe.
5. Repeat the report with fresh synthetic keys. Compare deterministic fields byte for byte. Count no additional samples for repetition. Publish no keys, databases, private captures or operational credentials.
