# A3Gate · IEEE PST 2027 [280]

Research progress and experiment preparation for IEEE PST 2027.

[Reproduce the public results](REPRODUCE.md) · [Anonymised working draft](manuscript/A3Gate_Public_Reproduction.pdf) · [LaTeX source](manuscript/A3Gate_IEEEtran_Working_Draft.tex) · [File checksums](SHA256SUMS)

Run `python3 -IB experiments/reproduce_public.py` with Python 3.12 and cryptography on Linux. This offline check uses public data and synthetic inputs. The [guide](REPRODUCE.md) also covers the optional upstream helper, [ASN.1 replay](REPRODUCE.md#optional-d4-codec-replay), [second decoder](REPRODUCE.md#second-asn1-decoder), [OCUDU comparison](REPRODUCE.md#standalone-ocudu-codec) and bounded model. The [laptop check](evidence/public_review_laptop_20261220.json) records the earlier public checkout at `3abb98c`.

## Status on 22 December 2026

[8 January review brief](docs/january-review.md) · [Laptop replication](evidence/r1_january_laptop_20261222.json) · [Offline checks](REPRODUCE.md#january-evidence-review). Run 2 achieved 50 consecutive VERIFIED commands. G2 still requires an independently confirmed acknowledged divergence.

| Work | Status |
|---|---|
| IEEEtran working draft | Migrated and compiled. |
| Experiment plan | Work packages and acceptance evidence mapped. The supervisor tracker covers 48 items. |
| WP1 evidence tooling | Offline summariser passed synthetic checks. The test data validate the tooling. |
| Earlier lab artifacts | August Milestone 03 archive and September KPM capture identified. Contents and checksums await verification. |
| Live WP1 / G1 | Complete on the single-cell, single-UE ZeroMQ bench. 30 matched ACKs and 30 sustained DU effects. [Aggregate evidence](evidence/wp1/g1_results_20261216.json) |
| R1 benign exhibit | Complete. A separate three-command run aligns 100 ms DU grant peaks and UE payload arrivals on the lab host clock. [Derived evidence](evidence/wp1/r1_benign_20261217.json) · [Vector figure source](manuscript/R1_Benign_Quota_Timeline.tex) |
| R1 benign variant matrix | Complete. 20 directed changes, 20 matched ACKs and 20 sustained DU effects. [Derived evidence](evidence/wp1/r1_benign_matrix_20261217.json) |
| WP2 benign holdouts | [Run 1](evidence/wp2_holdout_20261217.json) verified 49/50. [Run 2](evidence/wp2_replication_20261218.json) verified 50/50 consecutively. Across the two runs, all 100 requests received ACKs, 99 were VERIFIED and one was UNKNOWN. |
| WP2 [paired effects](evidence/wp2_paired_20261222.json) | The [laptop comparison](evidence/wp2_pair_review_laptop_20261222.json) matched all five files. The [derived table](evidence/wp2_paired_20261222/paired.csv) shows exact reference peaks in all 200 bins. At 49/50 schedule positions both runs verified, yet UE packet counts differed in 42 of those 49 pairs. Run 1 position 34 remained UNKNOWN because one bin had 48 populated slots. [Review procedure](REPRODUCE.md#paired-wp2-effect-replay) |
| WP2 [later observations](evidence/wp2_persistence_20261219.json) | All 39 later windows matched for 90/100 commands. Sparse slot coverage affected 30 of 3,900 overlapping windows across ten commands. No sustained overshoot candidate appeared. |
| WP2 [coverage audit](evidence/wp2_coverage_20261219.json) | 17 of 4,000 distinct later bins fell below the slot minimum. They formed 13 episodes. None of the ten affected schedule positions recurred across runs. A separate synthetic A1–A3 regression matched all ten checks. |
| R1 [restart review](evidence/r1_restart_review_20261219.json) | The final 100% restoration and the next run’s baseline both reached 48 PRBs. The subsequent 20% setting reached 10 PRBs. No lower cap was observed across the restart. D3 remains open. |
| R1 [loaded baseline](evidence/r1_loaded_20261219.json) | Both 100 ms bins reached 48 PRBs after recovery. This check issued no control. [Compare setup records and replay the baseline](docs/experiment-runbook.md#d3-context-and-baseline-audit). |
| R1 [D3 scope audit](evidence/r1_d3_scope_20261219.json) | The two setups differed in transport while UE numbers recurred. Scope continuity remains unestablished. |
| R1 [D3 restart pilot](evidence/r1_d3_pilot_20261219.json) | One inconclusive attempt. Peaks fell to 10 PRBs after the 20% ACK. The [timing replay](evidence/r1_d3_timing_20261219.json) placed the last captured source packet 3.521 s before the stop marker. That leaves [35 empty source bins](REPRODUCE.md#restart-source-coverage) of 100 ms each. The [laptop replay](evidence/r1_d3_guard_laptop_20261221.json) blocked the actual stop marker. One of 135 provisional passes ended UNKNOWN in a sweep of 170 overlapping windows. All 123 final UE datagrams had [unique earlier source-prefix matches](evidence/r1_d3_delivery_20261219.json), with capture gaps of 8.356–8.374 s. The new attachment reached 48 PRBs before the 100% control. |
| R1 D2 second writer | [Single-writer control](evidence/r1_d2_control_20261219.json) qualified 96/98 adjacent pairs. [Paired audit](evidence/r1_d2_attribution_laptop_20261220.json) found 95 pairs that also received a refreshed reservation. A second approved writer remains unverified. |
| R1 D4 input limits | [Two hosts](evidence/r1_d4_local_laptop_20261220.json) reproduced the same 113 cases. The [replicated helper comparison](evidence/r1_d4_prepack_laptop_20261220.json) mapped −1 to 0 and 101 to 100 before packing. Both hosts [reproduced](evidence/r1_d4_codec_laptop_20261220.json) 101 distinct messages from 103 proposals. The [laptop decoder check](evidence/r1_d4_decode_laptop_20261220.json) matched all 103 cases. The [laptop](evidence/r1_d4_native_laptop_20261221.json) reproduced the [OCUDU comparison](evidence/r1_d4_native_20261220.json). Live D4 remains open. |
| R1 D4 integer widths | The [replicated field audit](evidence/r1_d4_lengths_laptop_20261221.json) traced the two or three bytes per message to zero-valued ratios. Counting each distinct message once gives 203 zero and 100 positive fields. Both hosts [matched 108 standalone integers](evidence/r1_d4_integer_laptop_20261221.json) per Python encoder. |
| [Archived writer values](evidence/r1_writer_values_20261222.json) | All 102 logged maxima matched the scheduled and decoded values. All 21 scheduled restorations logged 100%. No writer timestamp fell outside the checked order. Upstream approval remains unverified. [Reproduction and D5 comparison](REPRODUCE.md#archived-writer-values) |
| Archived E2 control frames | [102/102 requests](evidence/r1_control_frames_20261221.json) contained the expected header and scheduled message in order. No reference occurred in any paired ACK. These were 100 earlier WP2 commands and two D3 pilot commands across five quota values. The WP2 UNKNOWN stands. |
| Decoded E2AP fields | [All 102 request and ACK pairs](evidence/r1_control_fields_20261221.json) matched by identifier. The decoded minimum, maximum and dedicated ratios were 0, the scheduled value and 0. [Reconstructed rows](evidence/control_fields_reconstructed/). WP2 attempt 34 carried the same restoration in both runs but only run 2 met the slot threshold. |
| R1 D4 fixed message | The [replicated](evidence/r1_d4_message_laptop_20261221.json) [offline reference](REPRODUCE.md#fixed-message-reference) matched the complete control message length and digest for 101/101 distinct asn1tools outputs and 0/101 OCUDU outputs. This check reuses one synthetic tree and excludes the control header and E2AP. |
| WP3 offline checks | [Approval](evidence/wp3_bindings_20261218.json) 10/10, [reservation](evidence/wp3_reservation_20261218.json) 21/21, [worker exit](evidence/wp3_process_exit_20261218.json) 26/26 and [integrated monitor](evidence/wp3_monitor_20261218.json) 38/38. [Reproduce locally](docs/experiment-runbook.md#wp3-offline-reproduction). |
| WP3 paired pilot | [Eight arms on 32 synthetic cases](docs/wp3-paired-pilot.md). The offline monitor blocked all 24 specified violations and admitted all eight controls. [Per-case results](evidence/wp3_paired_20261218.json) |
| WP7 formal pilot | [Bounded TLA+ model](docs/wp7-bounded-pilot.md). TLC checked 2,112 distinct states. An external change can remain unobserved at dispatch. [Searches and counterexamples](evidence/wp7/r3_pilot/summary.json) |
| WP7 implementation pilot | [Ten Python boundary changes](docs/wp7-mutation-plan.md). Existing suites detected 5/10, rising to 10/10 with targeted tests. [Report](evidence/wp7/boundaries_20261218.json) |
| WP3 local release | [14 local receipt checks](docs/wp3-release-audit.md) matched. [Laptop replication](evidence/wp7/local_replication_20261218.json) matched. Live credential isolation and gated E2 release remain unverified. |
| WP3 deployment review | Both [archive subsets](evidence/wp3_deployment_20261218.json) matched the direct scheduled writer. Each service retained its image ID across the two archives and the later snapshot. |
| WP3 process handoff | [19 steps in four offline scenarios](evidence/wp3_handoff_20261219.json) matched in ten development runs. [Three laptop reports](evidence/wp3_handoff_laptop_20261219.json) matched exactly. |
| WP3 checked recovery | [Two 25-step offline sequences](evidence/wp3_reconcile_20261219.json) tested a signed baseline observation and separate approval after interruption. [Laptop reports](evidence/wp3_reconcile_laptop_20261219.json) matched 3/3. |
| WP3 process startup | [Seven roles and four synthetic markers](docs/wp3-release-audit.md#descriptor-inheritance) yielded four intended grants and 24 closed slots under explicit assignment. [Development results](evidence/wp3_inheritance_20261219.json) and [three matching laptop reports](evidence/wp3_inheritance_laptop_20261219.json) |
| WP3 named files | The [laptop](evidence/wp3_file_access_laptop_20261219.json) matched all three configurations in three runs. Landlock allowed four designated reads and denied the other 24 reads and all 28 write-only opens under the scoped policy. The [development host](evidence/wp3_file_access_development_20261219.json) lacked Landlock. |
| WP3 read-back | [Offline replay](evidence/wp3_readback_laptop_20261219.json) reproduced 100 frozen reviews. Fresh evidence supported 96/98 local reservations. One prior UNKNOWN and one sparse refresh blocked the other two. |
| WP3 timing audit | [Laptop audit](evidence/wp3_readback_timing_20261219.json) matched 294 decisions. Eligibility was 96/98 at 50, 75, 100 and 150 ms and 97/98 at 0 and 25 ms. Only one pair changed. |
| WP8 pilot | One batch of 1,000 local jobs per host. Median and p99 were 8.628 and 66.433 ms on [development](evidence/wp8/local_development_20261219.json) and 14.187 and 21.632 ms on the [laptop](evidence/wp8/local_laptop_20261219.json). |
| WP8 graph timing | At 10, 100 and 1,000 signed events the medians were 1.301, 13.245 and 134.655 ms on the [development host](evidence/wp8/graph_development/graph.json) and 2.431, 24.791 and 252.917 ms on the [laptop](evidence/wp8/graph_laptop_20261219.json). Each host recorded 1,000 passes per size. |
| WP8 [threshold audit](evidence/wp8/graph_thresholds_20261219.json) | At 100 events, 5/1,000 development passes and 482/1,000 laptop passes reached 25 ms. At 50 ms the counts were 0 and 4. This reuses the synthetic batches. |

## Next milestone

The [first rehearsal](evidence/r1_d3_preflight_20261221.json) stopped before the tunnel probe because the UE log contained a release. A [separate probe](evidence/r1_d3_session_20261221.json) recorded release in both logs, zero replies to five pings and no fresh grants. After [recovery](evidence/r1_d3_recovery_20261221.json), all five pings returned with 10 fresh grant lines. In [one completed load-only rehearsal](evidence/r1_d3_rehearsal_20261221.json), the source check finished 48.756 ms before the virtual marker. The [archive audit](evidence/r1_d3_archive_20261221.json) counted 182 source packets in the final 50 ms and 18,226 over the next five seconds. All 50 reserve bins qualified. [Replay and UE scope](docs/experiment-runbook.md#d3-rehearsal-audit-and-ue-scope). The D3 lower-cap restart was inconclusive. The last two pre-stop bins lacked source traffic and UE scope continuity remains unestablished. Before the [8 January probes](docs/experiment-runbook.md#january-scenario-review), keep the original proposal and the effective value distinct and document the observation window. Verify the intended service identities, write permissions and recovery authority separately before claiming live mediation.

Run 2 meets the benign sequence requirement for G2. R1 and G2 still need an acknowledged divergence supported by independent observations. [Compare the two private runs locally](docs/experiment-runbook.md#wp2-replication).

## Project files

| File or folder | Contents |
|---|---|
| [Progress log](docs/progress.md) | Verified preparation, evidence gaps, and the next checks |
| [Experiment runbook](docs/experiment-runbook.md) | Work packages, acceptance criteria, and experiment sequence |
| [Supervisor item tracker](docs/supervisor-items.md) | Status of all 48 review and experiment items |
| [WP1 tools and templates](experiments/wp1/) | ACK semantics, campaign reviewer, CSV schemas, offline summariser and synthetic checks |
| [WP1 evidence index](evidence/wp1/) | G1 aggregate results and earlier lab inventory |
| [Anonymised IEEEtran working draft](manuscript/A3Gate_IEEEtran_Working_Draft.tex) | LaTeX source for the current working draft |
