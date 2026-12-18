# Paired admission pilot

This offline pilot tests whether an admission decision agrees with a common, manually specified requirement. It uses the synthetic HUMAN policy in the [pinned monitor](../experiments/wp3_monitor.py). It stops at local reservation. There is no radio, external service, model call or measured remote outcome.

## Scoring plan

The [schedule](../experiments/wp3_pairs.csv) defines 32 distinct fixtures, each evaluated once per arm. Eight should permit reservation and 24 should block it. Pass only the fixture inputs to the arms. Use the expected decision for scoring afterwards. The Full reason column checks the pinned implementation separately and never determines another arm's verdict. Keep any disagreement visible. A missing capability in a baseline is a design difference and carries no penalty on its own.

Report admissions among the 24 block cases and rejections among the eight allow cases separately. Retain the reason for every decision. Count a missing output or an incomplete pair as an incomplete run. Repeat runs check deterministic reporting, with no increase to the denominator. These are chosen cases, so do not infer a population probability or pool decisions across arms.

## Inputs and comparisons

Each arm sees the same proposed command, signed chain, request ID, request-level approval, logical time and initial history for its fixture. Use a fresh context per fixture. Hold the ID constant when changing a run, quota, target or observation. Present the original candidate approval in the four old-approval cases and renew it for their four controls. A valid ID-level approval remains available in both. Damage both forms of approval in the signature control. This gives the two approval designs the same corruption condition.

| Arm | Admission semantics |
|---|---|
| B0 | Check command schema and types. |
| B1 | Add target membership and the allowed quota set. |
| B2 | Add policy and a signed request-ID approval. Record the decision. |
| B3 | Add current policy and state versions, unexpired lease and request-ID idempotency. |
| B4 | Record the chain digest alongside B3. Logging has no veto. |
| Full minus graph | Model exact candidate approval, policy, version, lease, nonce, candidate and target-status checks. Omit graph validation, including evidence age and separation. Assume fresh issuance for a permitted candidate. |
| Full minus read-back | Run the pinned monitor with target status and observation validity masked as fresh VERIFIED. Keep the actual registry versions and consumption history. |
| Full | Run the unmodified monitor with the supplied state. Check its SQLite changes against the decision. |

B0–B4 are cumulative local decision patterns. The graph ablation is a decision model for these fixtures. The read-back ablation isolates sensitivity to supplied state in the admission path. It does not simulate an observer or determine R5 containment. B4 and B3 must agree on admission. Treat a difference as a harness error.

## Boundaries

At logical time 1000 ms, a 900 ms sample is valid and an 899 ms sample is stale. A 901 ms sample expires by reservation at 1002 ms. A state lease expires at its upper boundary. For history cases, start with a consumed original request, nonce and candidate and a reconciled VERIFIED target. This isolates reuse checks from PENDING. Compare a repeated ID, cross-target nonce reuse and candidate reuse under a new ID with fresh controls. State cases change only status or validity on an otherwise fresh input.

The pilot covers selected A1–A8 properties and companion controls. Full R2 needs a separately fixed campaign, additional families and mutation coverage. A11 requires a residual-risk analysis. R5 needs observed outcomes and subsequent decisions.
