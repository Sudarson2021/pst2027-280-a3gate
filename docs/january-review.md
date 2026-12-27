# Evidence for the 8 January 2027 review

**Snapshot on 27 December 2026. G2 remains open.** The second WP2 holdout met the 50 consecutive VERIFIED criterion. No acknowledged divergence has been independently confirmed. The next decision is which scenario has sufficient evidence of authority, target scope and observation quality to support a live test.

The [22 December laptop review](../evidence/r1_january_laptop_20261222.json) passed ten tests, checked five earlier manifests and reproduced the public report byte for byte. The four local approval and proposal combinations below gave the same outcomes on both hosts. No new radio trial occurred.

**Recommendation for 8 January.** Prioritise D4. Review whether the adapter can retain the original proposal, its approval and the validated effective quota in a single record. A rejected proposal ends at validation. For any separately authorised in-range dispatch, require a link to the E2 response and independent read-back. This review does not initiate a live trial.

## Which process can dispatch a command?

The [27 December review](../evidence/wp3_deployment_20261227.json) confirmed the direct scheduled writer in both WP2 archive subsets. The two observed services were running. Each matched its own archived image, consistent with the [18 December review](../evidence/wp3_deployment_20261218.json). The sampled role categories agreed with the [23 December check](../evidence/wp3_writer_authority_laptop_20261223.json). The laptop verified the three private files locally. The public record preserves the reported manifest digest.

These snapshots cannot identify a writer loaded at runtime or establish whether the gate controls all dispatches. The inspection sent no E2 requests. **Deployment, writer authority and credential isolation remain unverified. Live D4 and G2 remain open.**

| Decision for 8 January | Evidence needed |
|---|---|
| Is a restricted adapter installed? | Ask the bench owner for the deployed revision and a redacted mapping of the gate, adapter and dispatch process. If the record is unavailable, retain the offline scope. |
| Did the gate mediate an authorised command? | For one existing in-range transaction, link the original proposal, approval, reservation and effective value to the writer input, E2 request and response, then the independent observation. Identify the run, position and attempt. Document the first missing link. |
| Does every dispatch require the gate? | Review the permitted writer paths, including recovery, and the evidence that rejected commands stop before dispatch. A single successful transaction cannot establish exclusivity. |

An independently confirmed acknowledged divergence is still required for G2. A rejection before dispatch, a missing record or sparse observations cannot meet that criterion.

## What the two runs establish

The [laptop comparison](../evidence/wp2_pair_review_laptop_20261222.json) checked all five original files and the published [50-row table](../evidence/wp2_paired_20261222/paired.csv). Both runs reached the reference peak in every scored bin. At position 34 the first run had only 48 populated slots in one bin against a minimum of 50, so its verdict remains UNKNOWN. The second run verified. Among the 49 jointly verified pairs, 42 differed in UE payload count. Peak agreement therefore leaves room for different delivery rates. This replay adds zero trials.

## Three testbed questions

| Scenario | What we have | What would resolve the question |
|---|---|---|
| D2. Did a second writer change the setting? | [One scheduled writer](../evidence/r1_d2_control_20261219.json) per run. 96 of 98 adjacent comparisons qualified. A later scheduled request can change the observed band. | Establish two separately approved writer identities, link each dispatch to its own request and response, and observe the first effect before the second write. Record whether the later command legitimately superseded the first. |
| D3. Did the cap still apply across restart? | [One pilot](../evidence/r1_d3_timing_20261219.json) with a 20% ACK and two initial 10-PRB peaks. Source counts were zero in both final pre-stop bins. Scope across reattachment remains unestablished. | Establish whether the obligation survives reattachment and how the old and new targets map. Only then consider a repeat with qualified source demand through the actual stop and observation after reattachment before restoration. The later load-only rehearsal cannot fill the original gap. |
| D4. Which value reached the controller? | [Offline checks](../evidence/r1_january_review_20261222.json) distinguish policy decisions from encoded values. All [102 writer values](../evidence/r1_writer_values_20261222.json) agreed with their schedules and decoded fields, including 21 logged at 100%. No live out-of-range trial is recorded. | Preserve the original proposal before conversion, its approval, the local decision and the exact effective value. If validation rejects it, record the rejection and stop there. For an authorised dispatch, link the encoded control to its E2 response and independently observe the applicable effect. |

## Why retain the original proposal?

With minimum and dedicated ratios set to zero, the [fixed helper and codec](../evidence/r1_d4_codec_20261220.json) gave proposals 100 and 101 the same 79-byte control message. Of the [102 decoded requests](../evidence/r1_control_fields_20261221.json), 21 were scheduled at 100% (ten per WP2 run and the D3 restoration). Their messages match both synthetic inputs within the tested integer grid from −1 through 101. This gives no evidence that a 101% command was sent. The count refers to repeated uses of a single message value.

| Signed maximum | Proposed maximum | Signature bound to this proposal? | Local monitor decision |
|---:|---:|---|---|
| 100 | 100 | Yes | Capability issued |
| 100 | 101 | No | Policy rejection |
| 101 | 100 | No | Approval binding rejection |
| 101 | 101 | Yes | Policy rejection |

The tests use synthetic keys. The isolated signature check tests agreement with the signed proposal. The integrated monitor evaluates quota policy before comparing the approved candidate. A signature on 101 can therefore verify while policy still stops issuance. The fixture ends at local issuance. The separate A1–A3 regression includes the clean control and nine checks varying run, maximum or target.

## What the adapter checks

The [laptop run](../evidence/r1_d4_trace_laptop_20261222.json) reproduced the development host's [46-case trace](../evidence/r1_d4_trace_20261222.json) byte for byte. Both hosts used the same codec versions. In each of the six substitution controls, the proposal, candidate, approval and capability content IDs matched the corresponding successful case. Each substitution left the reopened ledger empty. These are repeated checks of the same cases. With the maximum set to 100% in both proposal and approval, three outcomes illustrate why we retain both sides of the conversion.

| Value offered to the adapter | Output record examined | Outcome after reopening SQLite |
|---:|---|---|
| 100% | 100% | One reservation, target PENDING |
| 101% | None. The adapter stopped before packing. | Empty ledger, target VERIFIED |
| 100% | Substituted record for 20% | Empty ledger, target VERIFIED |

The helper would encode 101% and 100% identically. Comparing its input to the approved value catches that change. In the last row 20% is an allowed quota, yet the recorded output disagrees with the approved command. The check rejects it before reservation.

We crossed six signed maxima with six proposals (20, 35, 50, 75, 100 and 101) and added four matching cases at −1, 0, 19 and 99. Five reserved and 35 stopped at issuance. Six additional controls changed one adapter input or replaced the output record for each allowed quota with the next one in cyclic order. All six stopped before reservation. These are selected software checks. The adapter comparison is part of the test fixture. It gives no evidence that the deployed writer enforces these checks, that the capability signs the encoded bytes or that the radio applied a command. [Reproduce both modes](../REPRODUCE.md#d4-approval-and-encoding).

The [final laptop check](../evidence/r1_d4_trace_archive_20261222.json) matched the reconstructed manifest and all four original files. The offline replication is complete.

**What changed after reservation.** In the [recording experiment](wp3-release-audit.md#recording-the-received-bytes), a separate local process wrote five exact receipts in 51 attempts. It refused every substitution of another allowed quota (20/20). It also refused all five valid bundles for another run even when the bytes matched. This distinction matters because the same command can appear in two different approval contexts. The gate and recorder trusted a shared database. No E2 request was sent.

**23 December update.** The [laptop report](../evidence/wp3_byte_handoff_laptop_20261223.json) matched both development modes. The [laptop capture review](../evidence/wp3_writer_authority_laptop_20261223.json) confirmed all five historical groupings. The two sampled services each showed only effective UID 0 in the Docker daemon’s view. This does not identify the earlier writer. Across three recordings, 101 of 102 requests shared their identifier and command digest combination with at least one other request. Adding an archive label makes every combination unique in this sample. A label does not grant permission. For a future authorised transaction, record the adapter revision, writer identity, approval, reservation and association at dispatch.

**27 December follow-up.** The [transport comparison](wp3-release-audit.md#transport-comparison) distinguished all 102 archived records using request IDs and ordered addresses and ports. Each holdout had a different endpoint tuple and each pilot command had its own. All 55 pairs with equal IDs crossed endpoint tuples. This leaves no repeated endpoint and ID combination on which to assess the added value of verification tags. The records still lack a link to an authorised writer.

**What reviewers can verify.** The [laptop comparison](../evidence/wp3_transport_review_laptop_20261227.json) matched the four original files. A separate [offline test](wp3-release-audit.md#signed-local-receipts) links an approved command to a gate-assigned worker public key and a signed receipt. Five of 35 attempts produced receipts. A simulated interruption after commit left a local record without a signature. A missing receipt alone cannot establish that no action occurred. The launcher selected the process. The experiment leaves open who controls the live writer key and whether every dispatch passes through the gate.

## Local receipt recovery

**Recommendation for the local recorder.** Save the signed preparation and command in one transaction. A worker that exits between two commits can leave the command without its signature. Recovery must check both against the retained assignment. Keep the target PENDING until independent evidence establishes the applied state.

The table counts **valid signatures in the reopened database** at five quotas per condition. The reply-only method never stores a signature. Its five normal replies verified, even though the stored count is zero.

| Worker exit point | Reply only | One commit | Two commits |
|---|---:|---:|---:|
| Before the record commit | 0/5 | 0/5 | 0/5 |
| Immediately after the record commit | 0/5 | **5/5** | **0/5** |
| Storage complete, before reply | 0/5 | 5/5 | 5/5 |
| Normal reply | 0/5 | 5/5 | 5/5 |

The [first comparison](../evidence/wp3_receipt_recovery_laptop_20261227.json) compared reply-only signing with joint storage. The [second comparison](../evidence/wp3_receipt_storage_laptop_20261227.json) held signing time fixed and compared one commit with two. Both hosts reproduced each table. All 20 common one-commit conditions agreed and appear once here. The rows describe selected process exits. They cannot estimate operational failure rates or demonstrate power-loss durability. [Reproduce this table](../REPRODUCE.md#review-saved-receipts).

**Where the evidence ends.** A signed PREPARED statement attests to preparation under a fixture key. A matching local record adds evidence of local commit. Neither establishes a live E2 transmission, acknowledgement or radio effect. No new radio trial is included.

**Decision for 8 January.** The [deployment review](../evidence/wp3_deployment_20261218.json) identified a direct writer in both WP2 runs. Restricted mediation remains unverified. Establish which component, if any, checks the approved command at the writer boundary. Review the [handoff evidence](wp3-release-audit.md#linking-approval-to-the-writer) before attributing a live transaction to the gate.

## What the writer recorded

The [writer audit](../evidence/r1_writer_values_20261222.json) matched all 102 logged maxima to the schedule and decoded fields. Each of the 21 restorations logged 100% before the helper call. None logged 101%. The logged values resolve the ambiguity at that point in the software. They cannot identify any earlier proposal or establish approval. The direct writer ran outside the offline monitor.

| Archive | Matched maxima | Logged 100% at restorations | Writer timestamp to request, ms |
|---|---:|---:|---:|
| WP2 run 1 | 50/50 | 10/10 | 1.575–6.446 |
| WP2 run 2 | 50/50 | 10/10 | 1.495–7.673 |
| D3 pilot | 2/2 | 1/1 | 2.274–3.157 |

These ranges include logging and clock placement. They do not isolate network latency. The pilot remains inconclusive and WP2 run 1 position 34 remains UNKNOWN.

## What a schedule check establishes

Both WP2 runs used the same 50 positions. The collector checked the frozen files before loading the schedule. The direct writer required 50 entries, the set {20, 35, 50, 75, 100} and a final 100%. We evaluated that rule separately from WP3 approval of one synthetic candidate at a time.

| Input at one position | Cases | Schedule rule passed | WP3 issued with original approval | WP3 issued with matching approval |
|---|---:|---:|---:|---:|
| Unchanged | 50 | 50 | 50 | 50 |
| Another allowed quota | 200 | 196 | 0 | 200 |
| 101% | 50 | 0 | 0 | 0 |

Each quota occurs ten times, so changing one value to another allowed quota preserves the set. Only the four changes at position 50 break the final restoration. A new approval can therefore satisfy WP3 at that position while the schedule still fails. At 101%, policy stops issuance before approval binding. These are [offline comparisons](../evidence/r1_d4_writer_review_20261227.json). No altered schedule was submitted. The 102 historical controls have no demonstrated link to a deployed approval gate.

The [laptop run](../evidence/r1_d4_writer_review_laptop_20261227.json) at `eb31038` passed nine tests and reproduced the 300 cases. It also checked the two frozen writer copies and helper and reproduced the 102 historical comparisons. The four reconstructed entries match the reported manifest digest. Repeating this grid adds no new radio observations.

## Does approval fix the order?

Consider positions 1 and 5. Both specify 20%. Exchanging their signed records leaves every quota in place. Each record carries a different synthetic run label. Its approval still refers to the same candidate after the exchange. A verifier needs an independent expectation to tell which record belongs first.

We froze a list of 50 candidate IDs, then considered each unordered pair once, always starting from the same order. The [offline comparison](../evidence/r1_d4_order_20261227.json) evaluates each column separately. A pair passes a command check only if **both** destinations pass.

| Positions exchanged | Pairs | Schedule rule passed | Only approvals moved, chains valid | Whole chains moved, chains valid | Whole chains matched expected positions |
|---|---:|---:|---:|---:|---:|
| Equal quotas | 225 | 225 | 0 | 225 | 0 |
| Different quotas, final position untouched | 960 | 960 | 0 | 960 | 0 |
| Different quotas, final position changed | 40 | 0 | 0 | 40 | 0 |

The 50 original chains passed at their own positions. The experiment used the same WP3 validator and a fixed logical time. The added check compared its returned candidate ID with the ID retained for the destination. A complete chain retains its internal approval when moved. Moving the expectation together with it would also preserve the match. The plan must therefore come from a separately trusted source.

**Decision for the lab review.** If execution order matters, establish who authorises the ordered plan, how the next position is selected and how recovery preserves that position. The fixture assumes these inputs. It tests no live enforcement, concurrent advancement, reservation or dispatch. [Reproduce the order comparison](../REPRODUCE.md#command-order).

The [laptop order check](../evidence/r1_d4_order_laptop_20261227.json) at `a61e074` passed all nine tests. The laptop matched the earlier writer manifest and all four original files. The reconstructed order manifest matches the digest printed by the laptop. The two hosts tested the same 1,225 pairs.

## Which observation belongs to a command?

**Keep the run ID with the command position.** Both runs restored 100% at position 34. Both reached 48 PRBs twice. Run 1 recorded 48 and 55 populated slots, so its first bin fell short of the 50-slot minimum. Run 2 recorded 94 and 97 slots. Using run 2's observation for run 1 would turn UNKNOWN into VERIFIED. The reverse would turn VERIFIED into UNKNOWN. The published records retain their own verdicts.

We used the [paired table](../evidence/wp2_paired_20261222/paired.csv) to ask how many observations could be assigned to each of the 100 acknowledged WP2 commands under four matching rules. An extra link pairs a command with another command's observation. We counted both directions and excluded the correct match. The D3 pilot is outside this comparison.

| Fields compared | Distinct groups | Commands with several matches | Extra links | Extra links with a different verdict |
|---|---:|---:|---:|---:|
| Quota | 5 | 100 | 1,900 | 38 |
| Run and quota | 10 | 100 | 900 | 18 |
| Position and quota | 50 | 100 | 100 | 2 |
| Run, position and quota | 100 | 0 | 0 | 0 |

These are [possible matches](../evidence/r1_d4_attribution_20261227.json) under incomplete records. We observed no actual misassignment. Run and position already identify a unique row here. Checking the quota adds a consistency check. A repeated attempt would need its own identity. [Reproduce the counts](../REPRODUCE.md#wp2-command-attribution).

**Decision for 8 January.** Ask the operator to trace one authorised in-range command from its original proposal and approval to the writer, recorded effective quota, request, response and qualified observation. Identify who controls the ordered plan and what survives a restart. The archived direct writer establishes only part of this sequence. A rejected input stops at validation. The matching exercise adds no evidence of live gate enforcement or acknowledged divergence.

The [laptop attribution check](../evidence/r1_d4_attribution_laptop_20261227.json) at `8ec07a9` passed seven tests, matched the original order manifest and four files, and compared both writer reports and all 200 scored bins with the archived runs. The four reconstructed entries match the operator's attribution digest. The holdout total stays at 99 VERIFIED, one UNKNOWN and zero DIVERGED.

## Can a valid command belong to the wrong run?

Consider the 100% restoration at position 34. The format and the approved quota alone cannot distinguish the two runs. We made a synthetic bundle for each of the 100 run and position combinations. Each bundle carried a distinct label. Both runs used the same quota at each position, so exchanging bundles preserved the control header and message bytes. We held the destination fixed while varying the supplied bundle or the plan.

| Condition | Local reservations | Receipts with verified preparation signatures after reopening | Final fixture state |
|---|---:|---:|---|
| Matching command and plan | 100/100 | 100/100 | PENDING |
| Other run, original recorder without a plan check | 100/100 | 100/100 | PENDING |
| Other run, expected candidate checked | 0/100 | 0/100 | VERIFIED |
| Plan required but absent | 0/100 | 0/100 | VERIFIED |
| Plan changed after reservation | 100/100 | 0/100 | PENDING |

VERIFIED is the simulated starting state. An early rejection leaves that state untouched. A late mismatch preserves the reservation and requires reconciliation. No arm sends an E2 request. These [development results](../evidence/wp3_plan_adapter_20261227.json) use a fresh local database per case, a trusted plan, a logical clock and disposable keys. They do not demonstrate live enforcement, plan advancement or actual radio effects.

**Laptop confirmation, 27 December.** The [operator's run](../evidence/wp3_plan_adapter_laptop_20261227.json) at `3759add` passed all seven tests. The laptop matched the original attribution manifest and its four files, then reproduced the adapter table byte for byte. The reported adapter manifest digest matches the reconstruction from the transcript and public table. Both hosts ran the same 500 synthetic cases. The 100 late changes left reservations pending with no receipt. A pending reservation alone cannot tell an operator whether an external action occurred.

**Next decision for 8 January.** Establish whether a restricted adapter is installed. If there is a deployment record, identify its revision and check which process owns dispatch. For one authorised transaction, trace the approval, reservation, exact writer input, E2 response and independent read-back. If there is no record, document the gap and agree who can supply it before planning a live trial. Keep the existing 99 VERIFIED, one UNKNOWN and zero DIVERGED WP2 outcomes separate from this replay.

**Deployment status for the meeting.** No deployment record was available for review. Writer authority remains unverified. Live D4 and G2 remain open. [Review checklist](wp3-release-audit.md#evidence-required-before-a-live-claim) · [Offline procedure](../REPRODUCE.md#wp3-offline-adapter)

## Benign timing control (D5)

The [laptop replay](../evidence/r1_d5_guard_20261222.json) moved the same two 100 ms bins 50 ms earlier. One of 100 verdicts changed. It matters because the milestone counts consecutive verified commands.

| Observation start | Verified commands | Unknown commands | Positions verified in both runs | Longest streak in run 1 | Longest streak in run 2 |
|---|---:|---:|---:|---:|---:|
| At ACK, exploratory | 98/100 | 2 | 48/50 | 33 | 34 |
| ACK + 50 ms, frozen | 99/100 | 1 | 49/50 | 33 | 50 |

Run 2 command 16 reduced the maximum from 100% to 75%. The [five 50 ms slices](../evidence/r1_d5_guard_20261222/) had 39, 46, 19, 13 and 48 populated slots. Starting at the ACK gave 85 and 32 slots. The second bin missed the 50-slot minimum. After the frozen wait, 65 and 61 slots carried data and both peaks reached the 39-PRB reference. Command 16 therefore split the earlier sequence into 15 and 34 verified commands. All 200 peaks at each start matched their references. Run 1 command 34 stayed UNKNOWN at both starts, with 47 and 48 slots versus 48 and 55.

Across 46 decreases, the laptop reported zero first-slice peaks above the new band in the first 50 ms. Neither start yielded a sustained overshoot candidate. The two windows share 150 ms per command, so this is one paired comparison. Keep the frozen rule as the primary result. The timing comparison cannot establish when the scheduler applied a command or which wait would be optimal on another bench. [Review procedure](experiment-runbook.md#d5-observation-start)

## Would the next reservation change?

The [laptop check](../evidence/r1_d5_review_laptop_20261222.json) matched all five original D5 files. The [offline comparison](../evidence/wp3_guard_decisions_20261222.json) then used each run's 49 adjacent command pairs, with the same approval and later observation in both conditions. We changed only when the initial observation began. The later observation always ended 50 ms before the next request.

| Initial observation | Run 1 reserved | Run 2 reserved | Total | Blocked next commands |
|---|---:|---:|---:|---|
| At ACK | 48/49 | 47/49 | 95/98 | Run 1 #35, run 2 #17 and #32 |
| ACK + 50 ms | 48/49 | 48/49 | 96/98 | Run 1 #35, run 2 #32 |

![For run 2 command 16, starting at ACK gave 85 and 32 slots. Waiting 50 ms gave 65 and 61. Only the latter met the 50-slot minimum in both bins.](wp3-guard-decisions.svg)

Run 2 command 17 proposed restoring 100% after the 75% cap. The later observation met the criteria in both conditions. With an immediate start, command 16 had left the target UNKNOWN. The monitor requires explicit recovery before another ordinary reservation. This blocked the proposed restoration in the replay. The direct writer had actually issued command 17 on the bench.

The [laptop check](../evidence/wp3_guard_decisions_laptop_20261222.json) matched all 98 public refresh labels to the archived bins and reproduced the decision report byte for byte. Across the two starts, 95 pairs reserved in both, two blocked in both and one changed. [Reproduce the comparison and figure](../REPRODUCE.md#observation-timing-and-the-next-reservation). Each pair starts with a fresh ledger. The comparison cannot predict what would have happened after a withheld command or measure live availability.

## Record for each future observation

Preserve the following in the private record and publish a redacted summary with checksums.

1. Record the scenario, trial ID, applicable policy and version, authorised writer and target context. Fix the scoring windows, stop conditions and restoration plan before the trial.
2. Retain the original proposed fields, approval reference, validation result and any conversion to the effective command. Keep local rejection, E2 failure, missing response and ACK distinct.
3. For a dispatch, link the request and response identifiers on the same association to the timestamped command. Note other writers, restarts or changes to target identity.
4. Record source demand, populated slots, DU grant peaks and UE delivery in each fixed bin. Retain missing or low-quality observations and report the restoration result separately.
5. Document the independent review of any candidate mismatch. Only a confirmed mismatch after an ACK under a still-applicable obligation can satisfy the remaining G2 criterion. A rejection, an observation gap or a change in throughput alone cannot do so.

[Reproduce the review](../REPRODUCE.md#january-evidence-review) · [Experiment runbook](experiment-runbook.md#january-scenario-review)
