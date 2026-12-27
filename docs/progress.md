# PST [280] progress

## 16 December 2026

- Recovered the Overleaf LaTeX, compiled an anonymised IEEEtran working draft and mapped all 48 supervisor items.
- Established a fresh E2 association, confirmed RC function acceptance, attached the test UE and passed 10 of 10 tunnel pings.
- Observed the first benign pilot sequence of 48 → 10 → 48 PRBs at 35 Mbit/s offered downlink.
- Completed WP1/G1 with ten cycles of 20%, 50% and 100%. The lab review matched 30 ACKs to 30 requests and observed 30 sustained DU effects. Steady peaks were 10, 26 and 48 PRBs respectively. All seven files in the lab campaign hash check passed.
- Recorded the [ACK semantics](../experiments/wp1/ACK_Semantics.md) and [aggregate evidence](../evidence/wp1/g1_results_20261216.json).

## 17 December 2026

- Completed one separate aligned benign R1 run with three matched ACKs and three sustained DU effects.
- Measured peak grant widths of 48 → 10 → 26 → 48 PRBs. The corresponding median UDP payload rates at the UE tunnel were 25.39 → 6.05 → 14.88 → 26.11 Mbit/s in the reviewed steady windows.
- Added the aligned timeline to the manuscript and indexed the [derived series, timings and input hashes](../evidence/wp1/r1_benign_20261217.json). The earlier 30-attempt G1 campaign remains a distinct sample.
- Completed the [20-variant benign matrix](../evidence/wp1/r1_benign_matrix_20261217.json) at 35 Mbit/s offered downlink. All requests received matching ACKs and exhibited sustained DU grant effects. The final restore returned the peak to 48 PRBs.
- Replayed 36 calibration commands with distinct DU slots and qualified source demand at 5 and 35 Mbit/s. The frozen rule requires 50 populated slots per 100 ms bin and at least 30 Mbit/s at the source in each of two bins after a 50 ms guard.
- Recorded [the first WP2 holdout](../evidence/wp2_holdout_20261217.json). All 50 commands received ACKs. The reviewer verified 40/40 capped settings and 9/10 restorations. Attempt 34 reached 48 PRBs twice with 48 and 55 populated slots. Its UNKNOWN verdict splits the verified streaks into 33 and 16. The final restoration was VERIFIED.

## 18 December 2026

- The second preflight stopped before capture when the UE tunnel was unreachable. After radio recovery, the schedule and reviewer matched the first run. Only two process ID checks in the collector changed.
- [Replication 2](../evidence/wp2_replication_20261218.json) verified 50 consecutive acknowledged commands, including all ten restorations. Both runs ended with a verified 100% restoration.
- The [coverage audit](../experiments/audit_wp2.py) reproduced the scored observations for command 34 in each run. Both peaks reached 48 PRBs in each run. The populated slot counts were 48 and 55 in run 1, then 94 and 97 in run 2. Run 1 retains its UNKNOWN verdict.
- Across the two runs, 80/80 caps and 19/20 restorations verified. Both sequences used the same order on one bench. G2's benign criterion is met.
- The lab [comparison](../experiments/compare_wp2.py) matched both archived reviews to the public counts. Across the 50 matched ACKs per run, request-to-ACK median, nearest-rank p95 and maximum were 0.8300, 2.983 and 4.452 ms for run 1 and 0.8165, 1.979 and 2.674 ms for run 2. These times include the UNKNOWN command. The 250 ms observation endpoint remains a design parameter.
- The [sensitivity replay](../experiments/wp2_sensitivity.py) reproduced all 100 frozen rows. The [nine comparisons](../evidence/wp2_replication_20261218.json) preserved all verdicts at 200 and 300 ms. At 500 ms, each tolerance yielded 48/50 VERIFIED in run 1 and 50/50 in run 2. No setting produced a divergence candidate. These 900 replay rows add no new R4 trials.
- The [paired audit](../experiments/audit_wp2_sensitivity.py) confirmed that command 9 (100% to 20%) in run 1 changed from VERIFIED to UNKNOWN only with the 500 ms window. At ACK +350 to +450 ms, 48 populated slots fell below the minimum of 50. Run 2 had 94 slots in the corresponding bin. Every bin in both runs reached 10 PRBs and met demand and delivery checks. The cause of the lower slot count is undetermined. Command 9 remains VERIFIED in both frozen runs. Run 1 command 34 remains UNKNOWN.
- The [WP3 offline pilot](../experiments/wp3_bindings.py) passed 10/10 synthetic checks in the development environment (Python 3.12.16, cryptography 50.0.0). The original approval passed. Changing just the run (A1), maximum quota (A2) or target (A3) caused the old approval to fail. In all three cases a new approval passed and a damaged signature failed. Two executions with fresh keys produced identical reports. Removing each binding individually in a test copy caused the corresponding reuse check to fail.
- The laptop [approval report](../evidence/wp3_bindings_20261218.json) reproduced all 10 verdicts on Python 3.12.3 with cryptography 41.0.7. The two local reports were byte-identical. Reconstructing the supplied JSON and the two-entry manifest reproduced the reported digest. The reports contain verdicts and environment information, with no keys or signatures.
- The [reservation pilot](../experiments/wp3_reservation.py) passed 21/21 synthetic checks in the development environment (Python 3.12.16, SQLite 3.55.0, cryptography 50.0.0). Ten executions produced identical reports. Each two-connection race reserved once, both with the same nonce and with distinct nonces for the same candidate. The pilot treats a signed candidate as single-use. An injected database error rolled back both writes. Reopening the database preserved the reservation and PENDING state. An explicit recovery step marked the unresolved target UNKNOWN and blocked further reservations.
- The [laptop reservation report](../evidence/wp3_reservation_20261218.json) reproduced 21/21 expected outcomes on Python 3.12.3, SQLite 3.45.1 and cryptography 41.0.7. Ten executions produced byte-identical reports. These are repetitions of one synthetic suite. No live dispatch occurred.
- The [process-exit pilot](../experiments/wp3_process_exit.py) passed 26/26 checks across three exit points in the development environment. Ten runs yielded identical reports. After either uncommitted write, a new connection found the original state and an empty ledger. Immediately after commit, the exact reservation and PENDING state survived worker exit. Fresh requests were blocked both before and after explicit reconciliation to UNKNOWN. This tests a spawned worker exiting with open database resources. It does not establish power-loss durability or end-to-end recovery.

### Pilot report integrity

The archived script at `f891123` produced `results.json` and `repeat.json`. Both have SHA-256 `8121f31e0c40f3ad3f6e1f4ce42329e16f74d8e1746ffc1d5c1a5c8e81dbb878`. The SHA-256 of `pilot.sha256` is `58337ef6b86b9f12a37af58a23aa1b8a194d2980681dc7a8f0ae4f5fd198e701`.

For the reservation pilot at `1898c0d`, the archived report was reconstructed from the pinned output format, the reported checks and the laptop versions. Each of the ten reports has SHA-256 `3a413a7bc7324f5a8d35a26a4d7f336898e42ca1d1e78eb48262e1e937ef8e4a`. Reconstructing the sorted ten-entry manifest reproduced the reported SHA-256 of `reservation.sha256`, `c72b6d7314322af82073b07803dbc380afce35c960599479f2da38898e6c8c35`.

For the [worker exit pilot](../evidence/wp3_process_exit_20261218.json) at `db10c98`, the pinned output format, laptop versions and console results reconstruct a report with SHA-256 `6c993e8672f8e258ef47631e35d26fc337f65999fbb9accaa8c8873d5e0744c3`. The manifest for ten identical reports reproduced the reported SHA-256 of `process-exit.sha256`, `3dfdf4daa769482f7962da38103f42746ef33d52c1b9b2c076d577714df97428`.

### Worker exit replication and offline integration

- The laptop matched all 26 expected outcomes in ten byte-identical executions (Python 3.12.3, SQLite 3.45.1, cryptography 41.0.7). The original VERIFIED state survived both pre-commit exits and one retry succeeded. After commit, the reservation and PENDING state persisted. The unrelated target remained VERIFIED, every integrity check passed and replay was blocked in all three phases.
- The [offline monitor pilot](../experiments/wp3_monitor.py) passed 38/38 fixture checks in ten development runs (Python 3.12.16, SQLite 3.55.0, cryptography 50.0.0). Six requests reserved successfully and 32 were rejected as expected. Each case compared the resulting database contents with the expected state. A reused nonce for a different candidate on the second target failed, while a fresh nonce succeeded. These are deterministic checks of a synthetic HUMAN-policy chain and local SQLite reservation.

### Integrated monitor replication

The [laptop report](../evidence/wp3_monitor_20261218.json) records 38/38 expected decisions and 38/38 matching database states. The monitor rejected 15 cases at issuance and 17 at reservation. The other six reserved successfully. In A1–A4, changing the run, quota, target or evidence invalidated the old approval. A fresh approval with the old capability failed. Renewing both allowed each change. The remaining checks cover freshness, role separation, chain integrity, policy and state versions, expiry, single use and target state.

Ten runs on Python 3.12.3, SQLite 3.45.1 and cryptography 41.0.7 produced identical reports. These are repeatability checks on the same 38 cases. The archived JSON was reconstructed from the deterministic fixture output and the reported laptop versions and checked against the console results. Its SHA-256 is `df3c5d5838a8c423ca43937e7375e2e05291e756f851915a5c4619f50e5b0526`. The ten-file manifest reproduced the reported SHA-256 of `monitor.sha256`, `01042d475d3ada8bc53c2456a336fd0ed4d0e4bec1e0cfa96d4e20829ccbbc06`. [Reproduction instructions](experiment-runbook.md#wp3-offline-reproduction)

The laptop subsequently confirmed an exact byte match between its original monitor report and the published JSON. All four offline suites reproduced the published reports on the clean checkout at `8797ae3`.

### Paired offline admission pilot

The [schedule and scoring plan](wp3-paired-pilot.md) at `b39b6ff` specify eight permitted controls and 24 cases requiring rejection. The [development run](../evidence/wp3_paired_20261218.json) recorded 256 decisions on those 32 inputs. All eight arms admitted every control. B0 through B4 admitted 23, 22, 21, 17 and 17 of the 24 block cases. The model without graph checks admitted eight, the monitor with masked read-back state admitted four and the unmodified monitor admitted none. All Full reason codes matched. Ten development repetitions produced byte-identical reports on Python 3.12.16, SQLite 3.55.0 and cryptography 50.0.0. Four regression tests checked the paired inputs, decisions, scoring with reversed labels and archived output. No E2 requests were sent.

The laptop reproduced the report byte for byte at `e63136e` using Python 3.12.3, SQLite 3.45.1 and cryptography 41.0.7. Four regression tests passed and ten executions matched. The SHA-256 of the reconstructed ten-report manifest matches the supplied digest `be76463f216f6e247870e81d022a65fb6179dc666c3051bd00ee8aa623cf61b5`. The sample remains 32 paired cases.

### WP7 bounded model pilot

The [bounded protocol](wp7-bounded-pilot.md) at `dad773a` passed the encoded P1–P5 checks and three auxiliary invariants in 2,112 distinct states. All 11 selected model changes triggered their expected invariant. Three separate probes cover an unobserved external change, successful dispatch by both owners and duplicate dispatch without nonce enforcement. Two development repeats matched the archived counts and action traces. The observation gap is a model result only.

The [laptop replication](../evidence/wp7/r3_laptop_20261218.json) at `db415ef` matched all 15 searches, including the counts, depth, invariant names and action traces. The full search took 1,765 ms including JVM startup. The console supplied the local manifest hash. The raw files stayed on the laptop.

### Python boundary mutations and local receipt pilot

The [plan at 24042bf](wp7-mutation-plan.md) fixed ten ordering operators in the WP3 synthetic monitor. On the [development run](../evidence/wp7/boundaries_20261218.json) the integrated suite detected M07–M10, and paired Full detected M06, M07, M09 and M10. Together they detected five. Both missed the two string-length endpoints, two integer endpoints and zero evidence age. The 26 targeted checks detected all ten. Changed rejection reasons alone did not count. For M08 the incorrect admission at expiry affected the next check in the same database. We count the site once.

The [local recording fixture](wp3-release-audit.md) matched all 14 cases in ten byte-identical development runs. Historical ledger membership was insufficient to establish active ownership. A separate current-owner record allowed the test to distinguish the two. Concurrent attempts left one local receipt. No E2 command was sent.

### Laptop replication and deployment scope

At `a05ced0` the [laptop report](../evidence/wp7/local_replication_20261218.json) confirmed two matching boundary reports, ten matching receipt reports and the earlier TLC manifest. The reconstructed 15-entry manifest matches SHA-256 `0de8f7ad8ee21e6e711a4c3baa8820635457daf50306ef034c5e3a8586f1cb29`. The script grouped JSON files before text files and the matching order placed receipt-10 before receipt-1. This checks consistency with the supplied output. Raw laptop files remain local.

The original benign writer directly invokes the control library. The manuscript distinguishes the live observations from the proposed restricted writer and synthetic release tests. The [read-only review](wp3-release-audit.md#read-only-review-of-the-lab-setup) has six offline tests. The [laptop review](../evidence/wp3_deployment_20261218.json) matched both archived source pairs to WP2_DIRECT. The image IDs matched over time for each service. The shared network and default user settings leave effective access unresolved.

## 19 December 2026

The [offline process experiment](wp3-release-audit.md#process-handoff) reproduced 19 steps in four scenarios across ten development runs. An exit after reservation left no receipt. An exit after recording left one. Explicit restart handling retained each count and demoted PENDING to UNKNOWN in both cases. This test uses temporary databases and ephemeral keys. The [laptop reproduction](../evidence/wp3_handoff_laptop_20261219.json) at `fa05565` matched all three reports. Reconstructing the five-entry manifest using the published report, printed environment and regenerated summary yielded the reported SHA-256 `b5abb70a4a969a9760e34ac0f174b461573697a0ecf3b92aa9b1addc1ae632a7`. The private files remain on the laptop.

A [separate offline experiment](wp3-release-audit.md#checked-recovery) starts from UNKNOWN after each interruption. Each 25-step sequence rejected 20 invalid reconciliation attempts, accepted an approved baseline observation, denied repeated approval, nonce reuse and the prior version, then recorded a new version-2 request. All ten development reports matched. The baseline is supplied by the fixture. No radio restoration or effective key separation can be inferred.

The [recovery replication](../evidence/wp3_reconcile_laptop_20261219.json) at `0ae096b` matched three reports and checked the previous handoff manifest and all five files on the laptop. Reconstructing the recovery manifest from the console and published reference yielded the reported SHA-256 `92aae0840a1a0d9263da301e5d017bc917e6f9313f4feb003e41c7e96d5a7823`. Each sequence added one new receipt. The earlier receipt in the second sequence explains the final count of two.

The [Linux startup experiment](wp3-release-audit.md#descriptor-inheritance) measured which of four synthetic markers seven workers could use after launch. Ten development reports matched. Explicit assignment gave four intended grants, with 24 closed slots. Six checks of the experiment and scorer passed. This is evidence about one delivery path under a trusted parent. The [laptop reproduction](../evidence/wp3_inheritance_laptop_20261219.json) matched all three reports and passed six tests. The reconstructed six-entry manifest matched the reported digest `f9f822aaea749db42e891e84f3e69c16a3dd77c44a685f3ba369c24d9ab37c6d`. The launcher withheld all four markers from each of the orchestrator, planner and critic.

The [named-file pilot](wp3-release-audit.md#named-files-after-launch) measures a different access path using disposable files. The development host ran the unrestricted control three times and passed all eight simulated scoring tests. The Landlock query returned ENOSYS. The [archived development report](../evidence/wp3_file_access_development_20261219.json) is INCOMPLETE. No restricted configuration was measured on that host.

The [laptop](../evidence/wp3_file_access_laptop_20261219.json) reported Landlock ABI 4 at `67599bf`. Three identical runs passed the unrestricted, empty and scoped comparisons. In each scoped run only the four designated reads succeeded. All 28 write-only opens were denied. These checks cover ordinary file opens on disposable markers. The subsequent laptop check verified the manifest, including its private executable, and matched all three reports to the reconstruction.

### Read-back before the next reservation

At 8cad069, six tests passed and the [laptop replay](../evidence/wp3_readback_laptop_20261219.json) reproduced all 100 WP2 reviews. The refreshed monitor reserved 48/49 pairs in each run. Run 1 retained the unresolved outcome of command 34. Run 2 lacked sufficient slot coverage immediately before command 32. No new radio commands were sent. These observations reuse two direct-writer traces and contribute no new trials to R4 or R5.

The [timing audit](../evidence/wp3_readback_timing_20261219.json) at df747d2 matched 98 pairs and 294 recorded decisions. The original 50 ms lead remains the reference. Run 2 pair 31 to 32 was the only change at shorter leads. The first bin held 53 slots at 25 ms and 47 at 50 ms. The run 1 unresolved restoration remained blocked. All six settings produced zero divergence flags on these reused observations.

### Local timing pilot

The [development batch](../evidence/wp8/local_development_20261219.json) measured 1,000 serial operations after 50 warm-ups. The median, p95 and p99 were 8.628, 31.772 and 66.433 ms. The total reached 25 ms in 66 cases and 50 ms in 20. The worker completed 81.807 local receipts/s. Reopening the database confirmed all 1,050 entries. Five checks passed. This benchmark uses synthetic signed inputs and logical validity. It excludes network exchange and online observation.

The [laptop batch](../evidence/wp8/local_laptop_20261219.json) at 64543ff passed five tests and checked the prior 588 timing rows. The local reviewer checked 1,000 samples and confirmed 1,050 records including warm-ups after reopening. Both machines used ext4. The laptop had a higher median and lower p95 and p99 than the development host. Hardware, runtime versions and background conditions were uncontrolled. Keep the batches separate.

| Host | Median ms | p95 ms | p99 ms | Max ms | At least 25 ms | At least 50 ms | Receipts/s |
|---|---:|---:|---:|---:|---:|---:|---:|
| Development | 8.628 | 31.772 | 66.433 | 173.979 | 66 | 20 | 81.807 |
| Laptop | 14.187 | 18.236 | 21.632 | 30.705 | 5 | 0 | 68.925 |

### Signed graph pilot

The [development run](../evidence/wp8/graph_development/graph.json) measured 1,000 validations per graph size after 20 warm-ups. Eleven regression tests passed. Each input pool contained five pre-signed graphs. The 10-, 100- and 1,000-event median times were 1.301, 13.245 and 134.655 ms. This covers one synthetic topology, with a larger number of parents at the proposal as size increases.

At 43665db the [laptop](../evidence/wp8/graph_laptop_20261219.json) matched the prior local manifest, 1,000 samples, summary and throughput. Its graph reviewer passed all 11 tests and verified 5,000 timed values. The following times are in milliseconds. Each batch cycled through five inputs per size.

| Events | Development p50 | Development p99 | Laptop p50 | Laptop p99 | Laptop max |
|---:|---:|---:|---:|---:|---:|
| 10 | 1.301 | 3.381 | 2.431 | 4.643 | 9.843 |
| 100 | 13.245 | 20.890 | 24.791 | 43.152 | 68.066 |
| 1,000 | 134.655 | 179.751 | 252.917 | 405.905 | 740.050 |

Each tenfold size increase raised median time by about 10.2 times on each host. Graph size and proposal input count varied together. Neither the observed scaling nor the difference between hosts identifies a causal mechanism.

The [threshold audit](../evidence/wp8/graph_thresholds_20261219.json) passed five tests and checked 5,000 elapsed values per host including encoding and signature verification. Both hosts recorded zero crossings at 10 events and 1,000 crossings at 1,000 events for both cutoffs. At 100 events the development counts were 5 and 0 at 25 and 50 ms. The laptop counts were 482 and 4, with longest runs of 11 and 3. Three laptop passes reached 50 ms in trials 201–300 and one in trials 501–600. No measured value equalled its cutoff. These are repeated validations of synthetic inputs. The private laptop audit manifest is recorded with the aggregates.

### WP2 observations after the frozen window

The laptop reproduced all 100 original reviews and E2 joins and matched all 12 published WP8 threshold rows. Seven persistence tests passed. The [exploratory screen](../evidence/wp2_persistence_20261219.json) examined the next four seconds after each frozen endpoint.

| Run | Commands matching throughout | Commands with uncertainty | Matching windows | Sparse windows | Candidates |
|---|---:|---:|---:|---:|---:|
| 1 | 44/50 | 6 | 1,928/1,950 | 22 | 0 |
| 2 | 46/50 | 4 | 1,942/1,950 | 8 | 0 |
| Combined | 90/100 | 10 | 3,870/3,900 | 30 | 0 |

Of the 3,120 capped windows, 3,100 matched. Of the 780 restoration windows, 770 matched. All remaining windows had insufficient slot coverage. Overlapping windows share a bin. The screen preserves the original 99 VERIFIED and one UNKNOWN and adds no independent trials. No candidate met the sustained overshoot rule.

### Coverage audit and separate approval regression

The [laptop audit](../evidence/wp2_coverage_20261219.json) passed six tests. Each command supplied 40 distinct later bins. All 17 sparse bins were interior bins. An episode of k consecutive sparse bins therefore affected k+1 overlapping windows. The 17 bins in 13 episodes account for all 30 uncertain windows.

| Run | Sparse bins | Episodes | Longest span | Affected attempts |
|---|---:|---:|---:|---|
| 1 | 13/2,000 | 9 | 300 ms | 2, 3, 9, 21, 27, 36 |
| 2 | 4/2,000 | 4 | 100 ms | 15, 19, 24, 28 |

All 17 peaks were within tolerance. The missing coverage prevents verification of the affected windows. All ten affected commands were originally VERIFIED. Run 1 attempt 34, originally UNKNOWN, had at least 81 populated slots in every later bin. Thus 89 commands met both the original criterion and every later window. This derived count leaves the original labels intact. No position was affected in both runs. Two runs cannot identify the cause of the sparse bins.

The [synthetic approval regression](../evidence/wp3_bindings_20261218.json) matched ten checks on Python 3.12.3 with cryptography 41.0.7. The original passed. For each change of run, quota or target, the predicate rejected reused approval and a damaged signature and accepted fresh approval. These fixtures do not test live enforcement.

### R1 restart review

The [laptop review](../evidence/r1_restart_review_20261219.json) passed four tests and corroborated the 89/100 joint count and the separate approval regression. Run 1 ended with a verified 100% restoration (frames 299 and 301, peaks 48 and 48 PRBs). Recovery setup frames 8 and 10 matched the transport of run 2. A control endpoint or SCTP tag changed across the two runs. The recovery capture was hashed at review time. Run 2 showed peaks of 48 and 48 PRBs before its first 20% command (frames 1 and 3), followed by verified peaks of 10 and 10 PRBs.

The archived ACK and next request were 9,895.957 seconds apart. This interval spans two separate measurements. The evidence cannot establish restart duration, continuous quota enforcement, or reversion of a lower cap. No D3 trial was added. A subsequent status check found a UE release as the latest visible context event despite running processes and established E2 and AMF associations.

### UE delivery check

At 21:18:21 UTC on 19 December the [lab check](../evidence/r1_ue_check_20261219.json) confirmed the Open5GS and UE routes but received zero of five ICMP replies. The previous context event was a release. The gNB log did not grow during observation. No current grants could be established from that log. All five diagnostic tests passed. This is a connectivity failure with an unresolved cause. It contributes zero control attempts and leaves D3 open.

The subsequent [recovery report](../evidence/r1_recovery_20261219.json) shows five replies from five probes and ten fresh grant lines. The recovery procedure stops the previous UE and runs its replacement in the foreground. The cause of the earlier release remains undetermined. This observation only establishes delivery during the check.

Both follow-up checks returned five replies and ten new grant lines each. In the [separate eight-second downlink test](../evidence/r1_loaded_20261219.json), the two scheduled 100 ms bins contained 80 and 91 populated slots. Both peaked at 48 PRBs. The source delivered 35.136 and 34.944 Mbit/s into the tunnel and the UE received 22.560 and 25.344 Mbit/s. These observations match the loaded reference. No quota request was sent, and the WP2 denominator remains 100.

The [D3 scope audit](../evidence/r1_d3_scope_20261219.json) reproduced both ping reports and both baseline bins from the lab archives. All six audit tests passed. The two setup captures each contained the request at frame 8 and response at frame 10. The endpoint and a directional SCTP tag differed. The same numeric mapping and target grant pattern appeared in the first 16 MiB of both logs. Seven source files matched the reference. None of these findings establishes that the new UE context inherited an earlier limit. The archive contains no test of a lower cap across this restart.

### Single-UE restart pilot

The [operator report](../evidence/r1_d3_pilot_20261219.json) records one inconclusive attempt. The 20% request received an ACK after 0.896 ms. Both post-ACK bins peaked at 10 PRBs under load. In the last 200 ms before the stop request the DU peaks still measured 10 PRBs, but both source bins recorded zero matching payload. UE delivery alone cannot qualify the demand check. The final state and interruption remain UNKNOWN.

The original UE console reported a forced exit after five seconds. The replacement received five of five ping replies and reached 48 PRBs in both loaded bins before the restore request. The 100% request received an ACK after 0.799 ms and both subsequent peaks were 48 PRBs. No additional change can be attributed to that request. The applicability of the old UE limit after reattachment remains unresolved. This pilot contributes no confirmed divergence and leaves the WP2 denominator unchanged.

### Timing replay of the same pilot

The [laptop replay](../evidence/r1_d3_timing_20261219.json) matched both controls, the new setup, six UDP captures and all five windows. All seven tests passed. Source packets spanned 30.023 s. The last one preceded the stop marker by 3.521 s and the beginning of the scored window by 3.321 s. The UE received 61 and 62 datagrams in bins with zero recorded source packets. The final matching UE packet followed the host marker by 142.342 ms. This marker precedes the signal request and does not measure radio shutdown. Both traffic wrappers returned 124. The generator's exact termination cause remains unresolved.

The nominal 30 s duration left insufficient time for the measured sequence. This explains the missing demand qualification. It does not establish where the late packets spent time. Keep the final bins UNKNOWN, count one inconclusive D3 trial and keep scope across reattachment unestablished.

### D3 delivery and process comparison

The [laptop comparison](../evidence/r1_d3_delivery_20261219.json) found a unique earlier source match for all 61 and 62 UE datagrams in the two bins, using the flow and first 32 payload bytes. The respective median capture gaps were 8,365.168 and 8,365.527 ms. No datagram in either bin was unmatched, ambiguous or reversed in time. All eight comparison tests passed. The matching rule does not verify full packet identity or locate the delay.

The gNB and UE process records, E2 endpoint and a directional SCTP tag changed. The two transport observations and the earlier UE policy cannot be treated as one continuous context. Retain one inconclusive D3 pilot. A longer flow alone would leave the scope issue unresolved. Defer any further restart until the lifetime of the original limit can be established.

### D2 scheduled changes on 19 December

The [laptop control](../evidence/r1_d2_control_20261219.json) at `436e60d` reproduced all 100 frozen outcomes. With one scheduled writer per run, 53/54 increases and 43/44 decreases qualified. Both 20% to 35% examples moved from 10 to 18 PRBs. Run 1 command 34 affected both neighbouring pairs. These dependent comparisons added zero trials. The direction follows from the disjoint bands once the later effect qualifies.

The [WP3 refresh replay](../evidence/wp3_readback_laptop_20261219.json) reserved 96/98 pairs. Both laptop executions of the [paired audit](../evidence/r1_d2_attribution_laptop_20261220.json) confirmed an overlap of 95 on the same 98 pairs. Run 1 pair 33 to 34 received a reservation before sparse coverage made the second effect uncertain. Run 2 pair 31 to 32 lacked recent coverage at admission, although the recorded change later qualified. Both methods excluded run 1 pair 34 to 35. The two executions reuse the same inputs and add zero radio trials.

The service snapshot showed seven running labels and one Python runner. A second approved writer remains unverified. The [synthetic comparison](../evidence/r1_d2_attribution_fixture_20261219.json) distinguished the two fully documented examples and left 13 controls unattributed on the development host. These examples assume a trusted observer and key registry.

### D2 reproduction and D4 development check recorded on 20 December

The private kit and GitHub checkout at `3882729` each passed eight tests. Both reproduced the same 15 synthetic outcomes. The reported manifest hashes differ because the commit labels and test durations differ. Reconstructing both manifests gave the reported hashes with identical report and summary contents. The laptop wrapper compares those files directly.

The [D4 local check](../evidence/r1_d4_local_20261220.json) exercised the existing WP3 HUMAN policy on the development host with Python 3.12.16, SQLite 3.55.0 and cryptography 50.0.0. Five of 113 signed inputs reached reservation. The schema rejected 10 and the policy rejected 98. After reopening each database, all 108 rejections retained the original state and empty ledger. Six development tests passed. No live E2 response or radio effect was measured.

### D4 laptop replication and helper comparison on 20 December

The [laptop run](../evidence/r1_d4_local_laptop_20261220.json) at `7a569a0` passed all six tests and matched the development JSON byte for byte. The two hosts exercised the same 113 inputs. The laptop also verified both D2 manifests and directly compared the reports and summaries. Both file pairs were identical.

On the development host we [isolated the quota helper](../evidence/r1_d4_prepack_20261220.json) up to construction of its Python message dictionary. With minimum and dedicated ratios fixed at zero, it preserved all 101 whole percentages and changed −1 to 0 and 101 to 100. In a separate path the WP3 policy reserved five of those whole percentages and rejected the other 96. It rejected both outside inputs before reservation. The helper and monitor were evaluated separately. Neither path sent a request.

The [laptop comparison](../evidence/r1_d4_prepack_laptop_20261220.json) passed eight tests and reproduced the same report on 20 December. Both ordering controls matched. The laptop used a separate kit based on `7a569a0`. This repeats the input set and adds no live trials. [Public reproduction](../REPRODUCE.md) now includes the original WP2 scorer, a synthetic test of its three verdicts, the plot inputs and a cross-check of the archived D2 and WP3 pair counts.

### Public reproduction and D4 codec check on 20 December

The [laptop transcript summary](../evidence/public_review_laptop_20261220.json) records 172 files verified and 144 tests passed at `3abb98c`. The public replay checked the aggregate of the measured WP2 runs (99 verified, one unknown). Its one synthetic overshoot was an invented regression case. The laptop ran the helper comparison without a codec at this revision.

The [development codec run](../evidence/r1_d4_codec_20261220.json) used the same 103 proposals in one offline sweep. Every header and message decoded to its expected structure and encoded again to identical bytes. The two endpoint pairs already shared their effective values before encoding. A common library handled both directions. This adds no E2 response, lab run or observed divergence.

### D4 codec replication and independent decoding on 20 December

At `07b0f8c`, the [laptop run](../evidence/r1_d4_codec_laptop_20261220.json) passed nine tests and matched the development report byte for byte. Reconstructing the four-entry manifest from the public report and reported console output gave the reported digest. The next lab wrapper can check all four original files directly.

On the development host, a [second ASN.1 implementation](../evidence/r1_d4_decode_20261220.json) compiled the same two schemas from source. Pycrate decoded the asn1tools output with full consumption and structure agreement for all 103 cases. The header was constant and the 101 distinct messages matched the original digests. In a separate check at 20%, pycrate raised `IndexError` during message re-encoding. The reason remains undetermined. This is a one-way comparison on the same synthetic inputs.

### D4 second-host decoding and standalone OCUDU comparison on 20 December

The [laptop check](../evidence/r1_d4_decode_laptop_20261220.json) at `b9efacb` verified the prior four files, passed eight tests and matched all 103 decoded structures with no remaining bits. It reproduced the separate pycrate re-encoding error at 20%. The reported manifest digest matched a reconstruction based on the transcript and public report.

The [development comparison](../evidence/r1_d4_native_20261220.json) used an isolated C++ build from OCUDU source and the same synthetic inputs. Every ratio triplet matched and all headers re-encoded identically. Message lengths changed from 79 bytes to 76 (two cases) or 77 (101 cases). Pycrate decoded the OCUDU output to the original structures in 103/103 cases. Asn1tools raised a ValueError in 103/103 cases. The results describe a codec pair and direction. They do not identify a nonconforming implementation. A fresh pycrate encoder also raised IndexError for the original 20% dictionary without a preceding decode.

## 21 December 2026

The [laptop](../evidence/r1_d4_native_laptop_20261221.json) reproduced the standalone OCUDU report at `b91c220`. Six tests passed. Both builds recovered all 103 quota triplets. For the OCUDU output, pycrate recovered every structure and asn1tools raised a ValueError in all 103 cases. The separate fresh pycrate encoder raised IndexError at 20%.

A [development replay](../evidence/r1_d4_lengths_20261221.json) located the 208-octet aggregate difference in the 208 zero-valued quota fields. The bytes around the three fields matched in every pair. This is a further analysis of the same synthetic messages. Live D4 remains open.

The [laptop audit](../evidence/r1_d4_lengths_laptop_20261221.json) at `161d6a9` matched the public field report byte for byte. Its reconstructed manifest matches the reported digest. Seven tests passed. This replication repeats the grid with the previously verified local build.

The [integer comparison](../evidence/r1_d4_integer_20261221.json) counts 203 zero and 100 positive fields after grouping by message digest. OCUDU widths differed from the signed reference only at zero. Both Python libraries matched the standalone reference on the development host for 101 effective values and seven additional sign controls. This test leaves both full-message exceptions unresolved.

The [standalone laptop replay](../evidence/r1_d4_integer_laptop_20261221.json) at `d39a594` passed nine tests and checked the four original length files. Asn1tools and pycrate each matched all 108 standalone integers. This leaves the earlier full-message exceptions unresolved.

The [development reference](../evidence/r1_d4_message_20261221.json) reconstructed one fixed Format 1 tree. Length and digest agreed with 101/101 distinct asn1tools messages and 0/101 OCUDU messages. The [method](../REPRODUCE.md#fixed-message-reference) records correction of an initial choice-index error. The introduction now links the benign grant sequence to Fig. 2. E-S1.5 remains partial while the acknowledged-divergence observation is open.

The [laptop message replay](../evidence/r1_d4_message_laptop_20261221.json) passed nine tests at `6e3a0f7` and matched the development report. Both hosts reproduced 101/101 asn1tools and 0/101 OCUDU length-and-digest matches for the distinct messages. This was a retrospective implementation comparison with no fresh E2 requests.

The [D3 timing calculation](../evidence/r1_d3_guard_20261221.json) puts the stop 33.544 s after the first matching source packet of the nominal 30 s flow. The final 35 complete 100 ms bins contained no matching source packets. The original trial remains inconclusive. No new trial has taken place.

### D3 archived demand check, 21 December 2026

The [laptop replay](../evidence/r1_d3_guard_laptop_20261221.json) reproduced all three fixed pre-restart windows. Both early source bins and both final source bins were empty at the actual stop. The early diagnostic returned BLOCK and the final observation remained UNKNOWN. The two UE counts were 61 and 62. The wrapper also checked all four D4 message files against the reconstructed manifest.

Among 170 overlapping endpoints in that same archive, 135 passed the early demand check. The final observation was in the low band for 134 of them and UNKNOWN for one. All 34 windows with two empty final source bins still showed UE delivery, adequate slot coverage and low peaks. This sweep cannot estimate reliability across independent trials. The virtual-marker script is ready for an operator run. No rehearsal result has been recorded.

### D3 rehearsal preflight, 21 December 2026

The [laptop transcript](../evidence/r1_d3_preflight_20261221.json) reports that the guard archive and original pilot manifest matched and 16 offline tests passed. The session guard found a release event in the UE console before the tunnel probe. This is one documented preflight stop, with zero completed rehearsals and no new measurement of delivery, demand, or latency. A repeated command fragment has no separate result. The cause of the release remains unknown.

### D3 session diagnostic correction, 21 December 2026

At 18:20:44 UTC the laptop ran revision `77e61e6` with Python 3.12.3. The four stopped-rehearsal files matched and 11 offline tests passed. The initial snapshot then raised `TypeError` because `Path.open` does not accept `opener`. The diagnostic ended before any tunnel pings. It produced no session verdict or completed session manifest. Preserve the partial directory separately. Current delivery remains unmeasured.

The reader now uses built-in `open` with symlink protection and checks the opened inode against the recorded inode. Regression tests exercise temporary log files, bounded tail reads, replacement during opening, symlinks and rotation. Rerun the [session diagnostic](experiment-runbook.md#d3-session-review) in a fresh output directory. The original restart verdict remains inconclusive.

### D3 delivery diagnostic, 21 December 2026

At 23:01:05 UTC the [corrected session check](../evidence/r1_d3_session_20261221.json) at `661116e` passed 15 tests. The boot, radio process identities and gNB log matched before and after the probe. Both logs ended in release. Both tunnel routes were present, but none of five pings returned. The gNB log gained zero bytes and contained no fresh matching grants. This supports RELEASE_WITHOUT_DELIVERY during the probe. The cause remains unknown. No load, restart or quota request occurred and the original D3 trial remains inconclusive.

### D3 radio recovery, 21 December 2026

The [laptop recovery](../evidence/r1_d3_recovery_20261221.json) at `c845f2e` verified the prior archives and passed 12 offline tests. The release recheck again returned zero of five replies. The operator restarted both radio processes and preserved the previous gNB log. The new E2 setup used frames 8 and 10 and accepted RC function 3. All five tunnel pings returned with a mean RTT of 27.977 ms. The fresh log slice contained 10 matching grant lines. This confirms delivery at the time of the check. The cause of release and policy scope across attachments remain unresolved. Recovery produced no load sample or quota request.

### D3 load-only rehearsal, 21 December 2026

At 23:18:33 UTC the [laptop run](../evidence/r1_d3_rehearsal_20261221.json) at `4f994d6` matched all twelve recovery files. The two test suites passed 11 and 16 checks. The recheck obtained five replies and ten fresh grant lines. The 45 s load then yielded one REHEARSAL_MATCH. The earlier attempt stopped before load and contributes no timing sample.

The observer counted 365 packets in each early bin. The 50 ms budget comprised 1.202878 ms to the reader observation, 0.041592 ms to compute the counts and 48.755530 ms remaining. Both baseline and both final peaks were 48 PRBs. The source extended 10.013954 s beyond the marker. All 50 reserve bins held at least 361 packets. The stored result matched closed-capture scoring on the laptop. No quota request or restart was part of the rehearsal.

### Rehearsal archive audit, 21 December 2026

At 23:27:26 UTC revision `7338ede` passed 10 tests. The [laptop audit](../evidence/r1_d3_archive_20261221.json) matched the two TShark series, the stored observer, fixed windows and 12 pinned configuration source files. Source counts in the five disjoint 50 ms bins were 183, 182, 182, 183 and 182. The last 50 ms was outside the provisional check. The five-second reserve contained 18,226 source datagrams, averaging 34.99392 Mbit/s. This is an audit of the same rehearsal. It supplies no new observation of quota persistence.

### Archived request frames, 21 December 2026

The [laptop comparison](../evidence/r1_control_frames_20261221.json) at revision `4b7cb81` passed 13 tests and verified the D3 audit manifest and its three files. The expected 8-byte header and 79-byte message occurred once each, in order, in both WP2 holdouts (50/50 each) and the D3 pilot (2/2). No reference occurred in the 102 paired ACKs. The 20% and 100% values each occurred 21 times, the other three values 20 times each. This reuses existing observations. The byte match for run 1 attempt 34 coexists with UNKNOWN for its effect. D3 remains inconclusive and live D4 remains open.

### Archived protocol fields, 21 December 2026

At 23:45:23 UTC the [laptop evaluation](../evidence/r1_control_fields_20261221.json) at `7d38bb6` passed both 13-test suites and verified the earlier five files. Pycrate decoded E2AP and asn1tools decoded the two E2SM-RC fields. All 102 requests and their ACKs matched by identifier. Style 2, Action 6 and F1AP ID 0 matched throughout. Both WP2 runs contained ten requests for each of the five quotas. D3 added one 20% and one 100% request. All minimum and dedicated ratios were zero. These are the same captures as the frame screen.

The [reconstruction](../evidence/control_fields_reconstructed/) reproduces the reported manifest. At WP2 position 34, the same decoded 100% restoration and two peaks of 48 PRBs gave different evidence quality. The first run supplied 48 and 55 slots and remained UNKNOWN. The second supplied 94 and 97 and verified. The D3 result remains inconclusive. Live D4 remains open.

### Paired WP2 observations, 22 December 2026

The [laptop replay](../evidence/wp2_paired_20261222.json) at `d89ffcf` passed 12 tests and verified the previous field manifest and its four files. It retained all 50 common positions. Both runs reached the exact reference peak in both bins at every position. Both runs verified all 40 cap positions and nine of the ten restorations. At position 34, sparse coverage left the first run UNKNOWN. The two D3 commands are excluded. This reuses the two holdouts and adds no trials.

The [original CSV and manifest](../evidence/wp2_paired_20261222/) resolve differences in an initial transcription at positions 20 and 41. All five files match the manifest. Rescoring the CSV reproduced the laptop table check byte for byte. In the 49 jointly verified pairs, 42 differed in UE delivery. The median absolute rate difference was 0.288 Mbit/s. The largest was 9.216 Mbit/s at position 50. This describes variation over 200 ms without assigning a cause.

### Laptop comparison and January review, 22 December 2026

The [original laptop comparison](../evidence/wp2_pair_review_laptop_20261222.json) at `19a3a46` passed 10/10 tests and matched all five files and the public CSV. The reported medians and maxima agree for both subsets. This is a repeat check of the same observations.

The [January review](january-review.md) links the two WP2 runs and the separate D3 pilot to the fixed codec grid. The 21 scheduled 100% requests share a message compatible with two synthetic proposals. The [offline monitor](../evidence/r1_january_review_20261222.json) issued a capability only for the 100/100 approval and proposal pair. Both proposed 101 cases stopped at policy validation. No new E2 command was sent.

### January evidence replicated on the laptop, 22 December 2026

The [laptop run](../evidence/r1_january_laptop_20261222.json) at `9699e0c` checked the D2 comparison, D3 timing, D4 codec, control fields and paired WP2 manifests. All ten tests passed. The JSON matched the [development report](../evidence/r1_january_review_20261222.json) exactly. The four reconstructed file hashes reproduce the reported manifest digest. The ten A1–A3 and clean-control checks and four synthetic combinations agreed. This adds no radio observations. D2 lacks an attributable second writer, D3 remains inconclusive and live D4 remains open.

### Writer records, 22 December 2026

The [original laptop run](../evidence/r1_writer_values_20261222.json) at `59912d2` passed 10 tests and checked the January and named-field receipts. The writer logged the scheduled and decoded maximum for all 50 + 50 + 2 controls. All 21 scheduled restorations logged 100%, none logged 101% and no timing exception appeared. The reconstructed four-file manifest matches the digest in the transcript. The writer logs cannot establish upstream authorisation. No radio trial was added.

### D5 observation timing, 22 December 2026

The [laptop comparison](../evidence/r1_d5_guard_20261222.json) at `e08f8aa` passed 11 tests. The writer manifest and four files matched. Replaying the exported table reproduced both summaries on the laptop. Moving the window start from ACK + 50 ms to the ACK left run 1 unchanged and made run 2 command 16 UNKNOWN for sparse slots. This changed the longest run 2 streak from 50 to 34. No sustained overshoot candidate appeared. The frozen WP2 verdicts stand.

The [original table and manifest](../evidence/r1_d5_guard_20261222/) and four reconstructed text files match the reported checksums. Independent assembly of the 50 ms slices recovered the published frozen bins. At both starts all 200 peaks were exact. In run 2 command 16 the two bins contained 85 and 32 slots at the ACK and 65 and 61 with the 50 ms wait. This accounts for the changed verdict without identifying application time.

### D5 laptop verification and next reservation, 22 December 2026

The [operator report](../evidence/r1_d5_review_laptop_20261222.json) at `5285169` confirms ten passing tests, both sets of verdicts and an exact match for the manifest and all five laptop files. The two schedules still represent 100 commands.

In [196 local decisions](../evidence/wp3_guard_decisions_20261222.json), varying the initial observation start changed only run 2 pair 16 to 17. At ACK the prior UNKNOWN blocked the ordinary reservation even though the refresh qualified. The 50 ms wait allowed it. We used the same later labels reconstructed from the published WP3 summary. This adds no live command or independently confirmed divergence.

### WP3 reservation replication, 22 December 2026

The [original laptop run](../evidence/wp3_guard_decisions_laptop_20261222.json) passed nine tests and matched both input manifests, all nine files and every archived refresh row. The public decision report matched byte for byte. Of 98 pairs, 95 reserved under both starts, two blocked under both and one changed. [The figure](january-review.md#would-the-next-reservation-change) shows why the immediate observation blocked the proposed restoration for run 2 command 17 in the replay. The direct writer issued it on the bench. The replay ends at each reservation and adds no radio observations.

### WP3 archive confirmation and D4 trace, 22 December 2026

The [final laptop comparison](../evidence/wp3_guard_review_laptop_20261222.json) confirmed the reconstructed WP3 manifest against all four original files. The public figure matched. This was a check of existing evidence.

The [D4 trace](../evidence/r1_d4_trace_20261222.json) joined synthetic approval, quota conversion checks and local reservation. The development run used the pinned helper and ASN.1 codec. An archive replay reproduced the report byte for byte. Of 46 cases, 35 stopped at issuance, one before packing and five at output comparison. Only the five matching allowed maxima reserved. All 46 database states matched after reopening. [Laptop procedure](experiment-runbook.md#d4-approval-and-encoding). Live D4 and G2 remain open.

### D4 laptop replication, 22 December 2026

The [laptop run](../evidence/r1_d4_trace_laptop_20261222.json) at `5242fb5` passed all seven tests with the pinned encoder and decoder. Its 46-case report matched the published JSON byte for byte. The [receipt check](../experiments/r1_d4_trace_receipt.py) reconstructed all four manifest entries and matched the reported digest. The six substitutions preserved approval content and left no reservations. The run added no radio observations. Live D4 and G2 remain open.

### D4 archive confirmation, 22 December 2026

The [original archive check](../evidence/r1_d4_trace_archive_20261222.json) at `946a6b8` matched `trace.sha256` and the four files it lists. This closes the offline replication check. It adds no encoder run or radio observation. The [handoff review](wp3-release-audit.md#linking-approval-to-the-writer) identifies the missing evidence between local reservation and dispatch.

## 23 December 2026

The [WP3 handoff report](../evidence/wp3_byte_handoff_20261222.json) records the 22 December development experiment. The [public reconstruction](../REPRODUCE.md#wp3-approval-to-writer) and pinned encoder produced identical reports. A separate worker recorded the exact bytes for the five unchanged commands. The other 46 attempts left the database unchanged. A separate duplicate submission to two workers left one receipt. Nine focused tests include transaction rollback and expiry at the boundary.

The fixture stops at local recording under one OS account. Live D4 and G2 remain open. The [release audit](wp3-release-audit.md#recording-the-received-bytes) distinguishes this check from the 102 earlier direct-writer transactions.

The [laptop handoff run](../evidence/wp3_byte_handoff_laptop_20261223.json) at `9ae5d0d` passed nine tests. Reconstructing the five entries from the transcript and public report reproduced the printed manifest digest. Both JSON outputs match the development report. These are repeated executions of the same test cases.

The [writer review](wp3-release-audit.md#can-the-fields-identify-the-writer) reconstructs five groupings of 102 historical requests. Request IDs and command digests alone distinguish 51 groups. The public calculation uses existing evidence. The [laptop procedure](experiment-runbook.md#wp3-writer-authority) checks the actual archives and samples current service account overlap separately. Current deployment and exclusive authority remain unverified.

## 27 December 2026

Recorded the [23 December laptop review](../evidence/wp3_writer_authority_laptop_20261223.json) at `fd230df`. All 12 tests and the synthetic decoder exercise passed. The laptop matched the original handoff manifest and all five files. The archived replay confirmed all 102 paired requests and ACKs. IDs and command digests grouped the requests into 49 pairs, one triple and one singleton. Both sampled services showed effective UID 0 in the daemon's view. The public reconstruction matches the reported five-entry authority manifest. No live trial or new writer attribution follows.

The [27 December laptop replay](../evidence/wp3_transport_laptop_20261227.json) at `806d445` passed ten tests and checked the earlier authority manifest and five files. Across the same 102 controls, four ordered endpoint tuples accounted for 50, 50, 1 and 1 requests. Of 5,151 unordered comparisons, 55 shared IDs and none shared both IDs and endpoints. The public reconstruction matches the four-entry transport manifest. [The grouping](wp3-release-audit.md#transport-comparison) leaves writer authority unverified.

The [original laptop check](../evidence/wp3_transport_review_laptop_20261227.json) at `b75411b` matched the four reconstructed files and their manifest. All nine tests passed. The same 102 controls reproduced all four groupings. This comparison added no radio observations.

A separate [local experiment](wp3-release-audit.md#signed-local-receipts) signed the worker assignment and receipt. Five of 35 attempts produced verifiable receipts, one per quota. All 20 cross-quota receipt swaps failed verification. A failure during signing left a committed record without a signed receipt. The [public examples](../evidence/wp3_signed_link_20261227/) use disposable keys. Live attribution remains open.

The [27 December laptop report](../evidence/wp3_signed_link_laptop_20261227.json) at `e501152` reproduced the outcome table for the same 35 synthetic attempts. All 11 tests passed. The operator checked seven files and verified the five fresh proofs in a new interpreter. The report records the observed manifest digest. The operator retains the run-specific proofs.

In the [recovery comparison](wp3-release-audit.md#receipt-recovery), 40 separate local cases varied quota, signing order and worker exit. Both methods preserved the byte record in all ten post-commit interruptions per method. Only the variant storing the signed preparation in the transaction preserved a signature in those cases. Each reserved target stayed PENDING.

The [27 December laptop comparison](../evidence/wp3_receipt_recovery_laptop_20261227.json) at `35a5e74` matched the original seven files and five proofs from the signed handoff. The operator reported 11 passing tests and an exact match to the development recovery table. The four reconstructed entries reproduce the reported manifest. Count the 40 cases once.

The [storage control](wp3-release-audit.md#receipt-storage-control) held signing time fixed. The [laptop run](../evidence/wp3_receipt_storage_laptop_20261227.json) at `d90ee78` passed all ten tests, matched the original recovery manifest and four files, and reproduced 20 paired conditions. Only the five exits immediately after the record commit gave different results. With deferred storage the record survived without its signature. Once storage finished both methods retained the signature. The reserved target stayed PENDING.

The [combined check](../experiments/wp3_storage_review.py) reproduces both reported four-entry manifests. All 20 shared one-commit conditions agree across the two comparisons. The [January review](january-review.md#local-receipt-recovery) counts this method once. The local comparison is complete. Deployment evidence is still required.

The [final laptop check](../evidence/wp3_storage_final_laptop_20261227.json) at `ec48c53` matched the original storage manifest and all four files. All 20 shared conditions agreed. The target remained PENDING.

The [D4 writer comparison](january-review.md#what-a-schedule-check-establishes) used the shared 50-position schedule once. All 200 changes to another allowed quota required a matching synthetic approval. The writer's separate schedule rule accepted 196. The four remaining changes removed the final restoration. No modified schedule was sent. Live D4 and G2 remain open.

The [laptop writer review](../evidence/r1_d4_writer_review_laptop_20261227.json) at `eb31038` reproduced all 300 synthetic inputs and 102 archive comparisons. The reported four-entry manifest was reconstructed from the transcript and public results.

The [order comparison](january-review.md#does-approval-fix-the-order) assessed all 1,225 exchanges of two synthetic records. All intact chains retained valid approval. A separate position check detected every exchange and passed all 50 controls. The check assumes a trusted order and makes no deployment claim.

The [order replay on the laptop](../evidence/r1_d4_order_laptop_20261227.json) matched the original writer files and all synthetic outcomes. In the [WP2 attribution review](january-review.md#which-observation-belongs-to-a-command), matching by position and quota left two possible observations for every command. Only position 34 had different verdicts across the runs. Retaining the run ID removed the ambiguity in this archive.

The [attribution replay](../evidence/r1_d4_attribution_laptop_20261227.json) confirmed the two archived writer reports and all 200 bins. The [offline WP3 adapter](january-review.md#can-a-valid-command-belong-to-the-wrong-run) checked a separately stored expectation at reservation and recording in 500 synthetic cases. A late plan change left the target PENDING in all 100 cases. The installation status of any restricted adapter remains unknown.

The [adapter laptop verification](../evidence/wp3_plan_adapter_laptop_20261227.json) at `3759add` matched all five published outcomes. Seven tests passed. The [receipt tests](../experiments/test_wp3_plan_adapter_receipt.py) check the transcript, original attribution digest, aggregate counts and scope. The 500 cases were repeated on a second host. No new radio trial took place.

The [27 December deployment review](january-review.md#which-process-can-dispatch-a-command) matched the earlier archive and service observations. The two historical WP2 runs used the direct writer. No current deployment record linked an approved proposal to the dispatch process. The reported laptop manifest covers three private files. This inspection added no radio observations.

## Next checkpoint

For [8 January](january-review.md), keep the frozen timing rule and establish whether a restricted adapter is deployed and where it records the handoff to the writer. For any authorised dispatch, link the effective value, request, response and independently observed effect. Record decision availability separately from the observation endpoint. Keep rejections and poor coverage separate from divergence. G2 still requires independent confirmation of an acknowledged divergence.

D2 requires two approved and attributable writers. Defer a repeat of D3 until the continuing policy obligation and target mapping across attachment are documented. Require fresh demand through the actual stop. The first pilot remains inconclusive.

Open work includes external conformance review, live stage timing for R7, the role map, restricted adapter and credential isolation, R2 comparisons, mutation coverage and observed R5 containment. The local fixture uses fixed schemas, a logical clock, 100 ms evidence age and 50 ms capability lifetime. General canonicalisation, full graph handling and live E2 mediation remain open.
