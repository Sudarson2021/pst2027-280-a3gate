# Restricted adapter evidence and gaps

The [offline fixture](../experiments/wp3_release_fixture.py) extends the synthetic WP3 tests with a local recording step. Its only output action is inserting a receipt into a temporary SQLite database. The [report](../evidence/wp3_release_fixture_20261218.json) contains outcomes and counts from the development environment. There are no real credentials, radio commands or live observations in these tests.

## What is covered

| Contract | Test and evidence | Limit |
|---|---|---|
| Distinguish historical consumption from active ownership | A database trigger binds the active nonce to the target within the original reservation transaction. After simulated reconciliation and a second reservation, the old owner fails even though its ledger row remains. | The reconciliation step is supplied by the test. Ledger retention alone cannot identify the current owner. |
| Recheck at release | The recorder samples the logical clock under a write lock and verifies the signed candidate and capability, PENDING owner, policy, version and lease. Three valid controls record receipts. Expiry, stale evidence, policy or version change, an expired lease and a different command block recording. | The clock is synthetic. The recorder has no production sender. |
| Block uncertain or mismatched state | UNKNOWN after simulated restart and DIVERGED after simulated mismatch both block recording. | The inputs are injected. Separate WP3 worker-exit tests cover actual local process termination. |
| Single local receipt | A repeated call and two simultaneous SQLite connections each leave one receipt. Results are checked after reopening, including unchanged ledger, target and owner rows. | The simultaneous case uses threads. No guarantee about retries across a remote transport follows. |
| Separate authority | The recording function accepts a public-key map. The harness generates all keys in the same process. | Process separation, permitted network paths and credential isolation are unverified. |

The ten identical executions are repeatability evidence for 14 selected cases. The receipt table and active-owner trigger belong only to this fixture. The ten comparison mutations target the earlier pinned monitor and exclude these additions.

## Evidence required before a live claim

1. Pin the restricted adapter revision and identify where reservation ownership and final version checks are enforced. Record a redacted role-to-process map and the intended writer for the permitted lab target.
2. Review the deployment configuration for distinct service identities, key ownership and allowed communication paths. Keep raw configuration, credentials, tokens and private identifiers off GitHub. Mark a missing observation unknown.
3. Use a local recording sink for controlled permitted and denied handoffs. Retain request IDs, decisions and counts. Check that a rejected request never reaches that sink and that recovery requires a new trusted observation.
4. For an authorised lab deployment, keep release, E2 response, applied-state evidence and subsequent containment separate. The TLA+ observation-gap witness and these local receipts cannot supply a live acknowledged divergence.
