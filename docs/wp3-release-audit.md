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

## Linking approval to the writer

The [D4 archive confirmation](../evidence/r1_d4_trace_archive_20261222.json) closes the offline reproduction step. The following records come from separate experiments. Equal quotas alone cannot link them into one transaction.

| Evidence | What it records | What remains unverified |
|---|---|---|
| [D4 trace](../experiments/r1_d4_trace.py) | The fixture compares the original proposal, approval, adapter input, decoded ratios and header and message digests before local reservation. | Which bytes a deployed writer received after reservation. |
| [WP3 release fixture](../experiments/wp3_release_fixture.py) | A separate SQLite transaction rechecks the pending owner, decision, policy, version and expiry. Its receipt stores nonce, target and quota. | The receipt contains no header or message digest. It cannot identify the bytes handed to a sender. |
| [Writer audit](../evidence/r1_writer_values_20261222.json) | All 102 logged maxima agreed with decoded controls. The [WP2 review](../evidence/wp3_deployment_20261218.json) identified a direct writer in both holdouts. | No approval or gate reservation links those captured requests to the synthetic checks. |

**Next evidence to collect.** Identify the adapter revision and the process that owns dispatch. For one authorised, in-range case, preserve the approval and candidate IDs, target and version, reservation owner and the exact header and message digests at validation and writer handoff. Link the same transaction to its E2 association and request identifiers, response and independent observation bins. Retain the raw identifiers privately. If a link is missing, report where the evidence stops.

### Schedule versus individual approval

We checked the original WP2 kit writer and helper source against their pinned digests. The writer's scheduled loop passes the maximum to the quota helper as the fourth positional argument. The helper maps this argument to the maximum ratio and bounds it to 0–100. The writer's schedule check already excludes 101%. The collector checks frozen file hashes before extracting values. The writer also has a separate recovery path outside the scheduled loop.

The [synthetic comparison](january-review.md#what-a-schedule-check-establishes) isolates the writer predicate from the collector. Its 196 accepted changes describe sequences that meet the predicate. Every changed vector differs from the original. No change to a frozen file, live dispatch or deployment of WP3 follows from this count. The next deployment evidence needed is a trusted record linking a single approved candidate and reserved bytes to the authorised writer and corresponding observed request.

The [order comparison](january-review.md#does-approval-fix-the-order) adds a separate requirement when the workflow prescribes a sequence. The reviewer must obtain the expected candidate for the current position independently of the presented chain. Authenticating a chain alone establishes its internal bindings. The fixture keeps an ordered reference in memory and assumes trusted selection of the next position. Live plan storage, advancement and recovery remain unverified.

### Expected candidate at reservation and recording

The [offline adapter](../experiments/wp3_plan_adapter.py) gives each synthetic run and position a distinct proposal context. The harness first fixes all 100 expected candidate IDs. Each trial loads one trusted destination in a fresh SQLite database. The offered bundle cannot choose this destination. A trigger checks the candidate before inserting a reservation. Another checks the received candidate before recording a receipt. A mismatch aborts the current transaction. The recorder stores its signed PREPARED statement and received bytes in the same transaction, then the auditor reopens the database and verifies them against the retained assignment.

[Five conditions](january-review.md#can-a-valid-command-belong-to-the-wrong-run) distinguish omitting both checks from requiring a plan and finding none. For a change between transactions the earlier reservation remains committed, so recovery still owes an independent observation. The fixture assumes trusted plan selection and storage. It uses one process and no E2 sender. It does not address plan provenance, concurrent changes to the current position, successive commands in a shared ledger, deployment identity or isolation.

### Recording the received bytes

The [new experiment](../experiments/wp3_byte_handoff.py) tests the local part of that link on five synthetic commands for cell-A. The human approval covers the candidate. The gate checks the typed quota and the exact header and message against the fixed encoding. A SQLite trigger saves both byte strings and the capability ID with the reservation. The transaction also records the owner and sets PENDING. The binding to bytes depends on this trusted transaction. The human does not sign a wire image.

A [separate process](../experiments/wp3_byte_writer.py) receives five signed events and two length-delimited buffers. Under a write lock it checks signatures, scope, logical validity, the active reservation, candidate and capability IDs, policy, version and lease. It compares header and message separately and stores the received buffers only on success. Reopening the database checks the bytes directly, the ledger and the target state. For each success the experiment also compares three content IDs and both byte digests to the corresponding [D4 control](../evidence/r1_d4_trace_20261222.json). Fresh keys sign these fixtures. Repeated content IDs indicate equal inputs across tests and cannot identify a historical lab transaction.

| Sequential test | Attempts | New receipts | Expected result |
|---|---:|---:|---|
| Unchanged 20%, 35%, 50%, 75% and 100% | 5 | 5 | RECORDED |
| Each allowed quota replaced by each other allowed value | 20 | 0 | MESSAGE |
| One changed header bit per quota | 5 | 0 | HEADER |
| Same bytes with a valid bundle for a different run | 5 | 0 | CANDIDATE |
| Repeat each recorded request | 5 | 0 | ALREADY_RECORDED |
| Short message, extra frame byte, wrong target, different nonce, reissued token, damaged approval at 100% | 6 | 0 | MESSAGE, FORMAT, SCOPE, OWNER, CAPABILITY, SIGNATURE |
| Expired capability, changed version or policy, expired lease, UNKNOWN at 20% | 5 | 0 | CAP_TIME, VERSION twice, LEASE, STATE |
| **Total** | **51** | **5** | [Individual attempts](../evidence/wp3_byte_handoff_20261222.json) |

Each quota uses its own database. The altered inputs precede the clean request and its replay. The last five state and time controls use fresh databases. Denials leave the pre-attempt state unchanged. The report lists the receipt count after each attempt, including any earlier receipt. These are selected checks with shared state within a group.

In a separate database, two workers received the same valid 20% request. One recorded it and one reported ALREADY_RECORDED. Reopening found one receipt. The harness does not force a particular interleaving. [Unit tests](../experiments/test_wp3_byte_handoff.py) also interrupt reservation and receipt writes with SQL errors and check rollback.

The processes share an OS account and trust the local database, public-key registry and logical clock. The fixture has no E2 sender. It cannot establish credential isolation, sole dispatch authority, delivery or exactly-once radio application. A live ACK and independent effect observation remain separate requirements. [Reproduction instructions](../REPRODUCE.md#wp3-approval-to-writer).

### Signed local receipts

The [27 December experiment](../experiments/wp3_signed_link.py) asks whether a reviewer can link a specific approved command to the key that signed its recording receipt. This is a new synthetic test. It does not assign retrospective approvals to the 102 lab controls.

For each quota the harness reserves one approved command in a separate temporary database. The [worker](../experiments/wp3_signed_writer.py) creates a fresh Ed25519 key and announces its public key on a pipe to the launcher. The gate signs an assignment containing that public key and the SHA-256 digest of the entire framed input. That input includes the length fields, five signed events, header and message. The capability binds the approval, candidate, lifetime and nonce. The human approval covers the candidate. Only the gate assigns the worker.

The worker checks the assignment signature, its own key and the complete frame. The existing recorder then rechecks the signed chain, active owner, validity and reserved bytes under the SQLite lock. After commit, the worker signs the assignment including the gate signature, the RECORDED result and logical tick 1001. The harness reopens the database and compares the stored row with the expected transaction. The signed receipt covers the assigned input and claimed outcome. It cannot independently establish database durability.

| Attempt in each database, in order | Result | Attempts | New signed receipts |
|---|---|---:|---:|
| Invalid assignment signature | GATE | 5 | 0 |
| Gate assigns another key | WRITER | 5 | 0 |
| Substitute the next allowed quota's message | FRAME | 5 | 0 |
| Substitute a valid bundle for another run, keeping the command bytes | FRAME | 5 | 0 |
| Gate signs the other run for this worker, keeping the original reservation | CANDIDATE | 5 | 0 |
| Original assigned request | RECORDED | 5 | 5 |
| Repeat the original request | ALREADY_RECORDED | 5 | 0 |

Each group shares one local reservation. The 35 selected attempts are dependent. The [proof check](../REPRODUCE.md#signed-local-receipts) reconstructs the frames from the fixed D4 vectors and verifies both signatures and the underlying events. In separate tests all 20 ordered swaps of receipts across distinct quotas failed. A simulated failure at signing left one committed database row and no signed response. Retrying returned ALREADY_RECORDED without a signature. Missing proof therefore leaves the outcome unresolved for an external reviewer.

The harness trusts the launcher, its pipe, the public-key registry, the local database and a logical clock. The gate accepts the key reported by the launched worker. No independent authority certifies it as a deployed writer. The processes use the same OS account. These results establish neither key isolation nor exclusive dispatch. The test makes no connection to the RIC and measures no radio effects.

The [laptop run](../evidence/wp3_signed_link_laptop_20261227.json) reproduced the 35 outcomes and verified five newly generated signatures. The saved proof check reuses the same five examples. It adds no transactions.

### Receipt recovery

Can a reviewer recover the worker's signed evidence when the process exits before returning the reply? The [development experiment](../experiments/wp3_receipt_recovery.py) used five quotas, two recording methods and four worker paths. Each of the 40 cases used a fresh worker, keys and a separate SQLite database with DELETE journalling and FULL synchronous mode. The launcher retained the signed assignment and expected input. The same checks on the approval, worker key, frame, current reservation and actual bytes preceded each record.

* **Post-commit** follows the original order. Commit the bytes, sign RECORDED and send the signature in the reply. This method has no local signature store.
* **Same transaction** inserts the bytes, signs PREPARED and inserts that signature under the same nonce before commit. Only after commit may the worker return it. The statement uses a distinct signing domain. It says the worker prepared this assignment. It cannot by itself demonstrate that a commit occurred.

| Worker path | Cases per method | Reopened records per method | Stored signatures, post-commit | Stored signatures, same transaction | Verified replies per method |
|---|---:|---:|---:|---:|---:|
| Exit after inserts before commit | 5 | 0 | 0 | 0 | 0 |
| Exit immediately after commit | 5 | 5 | 0 | 5 | 0 |
| Exit with reply ready before sending | 5 | 5 | 0 | 5 | 0 |
| Return normally | 5 | 5 | 0 | 5 | 5 |

The ten interrupted post-commit cases per method include both rows where the worker exited after committing. The five normal controls also explain why receiving a valid signature and storing one are different observations. This comparison changes both the signing point and local storage. It cannot isolate the effect of signing order alone.

On reopening, the checker verifies the retained approval chain, capability and gate assignment at the original logical tick. It requires the exact committed row and a valid worker signature for that assignment before reporting RECORD_AND_PROOF. A missing signature yields RECORD_ONLY. Orphan, mismatched and damaged evidence fails verification. A second lookup must agree. Neither lookup signs, retries or dispatches. The target stays PENDING even if no record survived.

The [published rows](../evidence/wp3_receipt_recovery_20261227.json) document controlled process exits. They do not establish power-loss durability, real-time feasibility, isolation from a compromised database, live writer authority, E2 delivery or radio effects. The extra signing operation runs under the write lock. Its cost was not measured.

The [27 December laptop check](../evidence/wp3_receipt_recovery_laptop_20261227.json) matched the 40 published rows byte for byte. It also checked the previous seven files and five signed examples. The reconstructed manifest matches the digest in the operator transcript. The original laptop files remain private.

### Receipt storage control

The previous comparison changed both the signing time and whether a signature was saved at all. In this [replicated control](../experiments/wp3_receipt_storage.py), both methods sign PREPARED inside the first transaction after inserting the local record. One inserts the signature immediately. The other holds it in memory, commits the record, then opens a second transaction, checks the nonce and inserts the signature. Both read back the signature before replying. Each case uses a temporary database and fresh keys.

| Worker path | Records recovered per method | Valid stored signatures with one commit | Valid stored signatures with two commits |
|---|---:|---:|---:|
| Exit before the first commit | 0/5 | 0/5 | 0/5 |
| Exit immediately after the first commit | 5/5 | 5/5 | 0/5 |
| Exit after storage, before replying | 5/5 | 5/5 | 5/5 |
| Normal reply | 5/5 | 5/5 | 5/5 |

Each [paired row](../evidence/wp3_receipt_storage_20261227.json) compares the same quota and worker path. The 20 conditions cover five quotas and four paths. They reuse the one-commit design from the earlier comparison. The checker reruns that method and matches every one of its rows to the original table. The three exit paths returned no reply. All ten normal replies verified.

The sole difference occurs when the two-commit worker has committed the record and still holds the signature in memory. A separate unit test forces an insertion failure in the second transaction and checks that the first record survives alone. These are selected exit points, so their frequencies do not estimate the probability of a failure. No test measures storage latency, power loss, E2 delivery or radio application. A signed PREPARED statement alone cannot prove commitment. The local checker requires the matching committed row. The target remains PENDING.

The [27 December laptop run](../evidence/wp3_receipt_storage_laptop_20261227.json) reproduced all 20 pairs and checked the four original files of the preceding recovery experiment. The [read-only review](../REPRODUCE.md#review-saved-receipts) reconstructs both reported manifests and matches each common one-commit row by quota and exit point, including reply status and reopened state. The [combined table](january-review.md#local-receipt-recovery) shows that shared method once. The two runs of the same design do not supply independent radio trials.

### Can the fields identify the writer?

The [23 December laptop transcript](../evidence/wp3_byte_handoff_laptop_20261223.json) reproduces the five-entry manifest. The fixed reconstruction and the pinned encoder each yielded the same public JSON as the development run. Count 51 sequential attempts once. The separate two-worker test left one receipt per execution. The digest comparison checks consistency of the supplied evidence. It cannot authenticate a host or person.

The historical records answer a different question. If an auditor knew the request identifiers and the exact command bytes, could they select a single record across the two holdouts and restart pilot? We grouped the [102 previously checked requests](../evidence/r1_control_fields_20261221.json) without using timestamps or row numbers. The [public reconstruction](../evidence/wp3_writer_authority_20261223.json) uses the [earlier decoder's](../experiments/r1_control_fields.py) checked requestor IDs (position in each holdout and 1 for both pilot requests), instance 0 and RAN function 3. For each quota we use the header and message digests verified by that decoder and present in the new recording fixture. The archive label is a dataset label supplied by the analyst.

| Fields used for grouping | Distinct groups | Requests alone in their group | Requests sharing a group |
|---|---:|---:|---:|
| Header and message digests | 5 | 0 | 102 |
| Requestor, instance and function IDs | 50 | 0 | 102 |
| IDs and both digests | 51 | 1 | 101 |
| Archive label and IDs | 101 | 100 | 2 |
| Archive label, IDs and both digests | 102 | 102 | 0 |

For example, the first request in each holdout and the pilot cap all used requestor 1 and a 20% maximum. The pilot restoration also used requestor 1, with 100%. With IDs and both digests there are 49 pairs, one group of three and one single request. This is expected reuse across recordings. It gives no indication of duplicate execution or a protocol fault.

The [laptop replay](../evidence/wp3_writer_authority_laptop_20261223.json) independently extracted IDs from the recorded request and ACK and hashed both request fields. All 102 pairs matched the projected IDs and digests at the correct positions. The operator also matched the original handoff manifest and all five files. Neither grouping nor an analyst's archive label proves which process had permission to transmit. No historical approval link can be inferred from matching a later synthetic receipt.

The [service check](../experiments/wp3_service_roles.py) separately samples the known xApp runner and E2 termination. It compares numeric effective UID sets in the Docker daemon's view. It verifies the project, service, container ID, running state, start time and restart count around sampling. It discards raw IDs. The snapshots are sequential. A short-lived writer may be absent and UID mappings may differ across namespaces. Shared or disjoint account numbers cannot establish who issued a historical request, whether a restricted adapter is installed, or who can use a credential. The tool never requests command lines, environment values or key material.

On 23 December the daemon reported just one effective UID in each service sample, zero in both. Both containers had privileged mode disabled and writable root filesystems. These flags and account numbers describe the sampled processes. They cannot identify an earlier writer or demonstrate shared credentials. The restricted adapter, exclusive writer and credential isolation remain unverified.

### Transport comparison

Can recorded transport fields distinguish the requests without analyst-supplied archive labels? The [follow-up script](../experiments/wp3_transport_scope.py) keeps the 102 existing request and ACK pairs fixed. It rechecks their frame joins, timing, command references and schedule order. It compares the IPv4 addresses and SCTP ports in request order and requires the ACK to reverse them.

For each row it groups the requestor, instance and function IDs alone and then adds the request header and message digests. It repeats both calculations with four different sets of transport fields.

| Transport fields added | Comparison |
|---|---|
| Endpoints | Ordered addresses and ports |
| Request direction | Endpoints and the request verification tag |
| ACK direction | Endpoints and the ACK verification tag |
| Both directions | Endpoints and both tags in direction order |

The script assigns a local number to each distinct tuple in order of first appearance. If the same tuple reappears later it retains its number. The counts pool the two holdouts and the pilot. Filenames, timestamps and positions never enter the grouping keys. The report omits raw addresses, ports and tags.

On 27 December, the [laptop replay](../evidence/wp3_transport_laptop_20261227.json) found the same grouping for all four choices. Each holdout accounted for 50 records on its own endpoint tuple. The pilot cap and restoration each occupied another tuple. IDs distinguished every record within its tuple. Combining IDs and endpoints therefore yielded 102 singletons, with or without command digests.

The [public check](../experiments/wp3_transport_review.py) compares every two different records once. These 5,151 comparisons reuse the same 102 controls. They are dependent and the rows below overlap.

| Fields equal in the two records | Unordered pairs |
|---|---:|
| Requestor, instance and function IDs | 55 |
| IDs and both command digests | 52 |
| Ordered endpoint tuple | 2,450 |
| Ordered endpoint tuple and IDs | 0 |

The 49 two-record ID groups contribute one comparison each. The four requests with requestor 1 contribute six more. Comparing the pilot restoration with each of the three 20% requests accounts for the three differences in command digests among the 55 comparisons. All 55 cross endpoint tuples. No repeated combination of endpoints and IDs remained to test whether a verification tag could distinguish it.

The ACK tag becomes available after dispatch. A unique record in this sample cannot establish a durable association identity, writer authority or live mediation. A repeated key alone cannot show replay. Reviewers can [reproduce the arithmetic](../REPRODUCE.md#transport-receipt-and-overlaps) from the anonymised spans. Checking the underlying transport fields requires the [original recordings](experiment-runbook.md#wp3-archived-transport-comparison).

## Evidence required before a live claim

1. Pin the restricted adapter revision and identify where reservation ownership and final version checks are enforced. Record a redacted role-to-process map and the intended writer for the permitted lab target.
2. Review the deployment configuration for distinct service identities, key ownership and allowed communication paths. Keep raw configuration, credentials, tokens and private identifiers off GitHub. Mark a missing observation unknown.
3. Use a local recording sink for controlled permitted and denied handoffs. Retain request IDs, decisions and counts. Check that a rejected request never reaches that sink and that recovery requires a new trusted observation.
4. For an authorised lab deployment, keep release, E2 response, applied-state evidence and subsequent containment separate. The TLA+ observation-gap witness and these local receipts cannot supply a live acknowledged divergence.

## Read-only review of the lab setup

The [review script](../experiments/wp3_deployment_review.py) checks two specific archived holdouts and the current configuration of the known xApp runner and E2 termination. The [lab wrapper](../experiments/wp3_review_lab.sh) first checks the 15-file WP7 manifest against the laptop digest. It writes a new private folder and never starts an xApp, changes a container, sends a radio command or tests network reachability.

### Historical evidence

The supplied WP2 kit uses a scheduled writer that calls the xApp control library directly. It has no WP3 approval, reservation or receipt step in its own send routine. An ACK from those runs cannot demonstrate enforcement of the proposed restricted adapter. The reference hashes are:

| Source | SHA-256 |
|---|---|
| WP2 writer | `abdcd0e0eb341f255c003ebe3fb44b221d7d71eb95c0bd564293526f1c25cebe` |
| First collector | `05d22ec95bae18315c940f30d3592e58733b7774b60c0ae2ad07963788e0eab5` |
| Second collector, reconstructed using the two reported replacement process IDs | `2927012ad10d749cfbc57fe0b6b85a42eb40c0cf372ef7f9929b6f9477b2c868` |

The review checks the published freeze and review digests, their link, the archived writer and collector files, the capture manifest and the capture metadata it authenticates. It checks this subset only. It does not reload packet captures or rerun the experiments. A different hash never establishes the presence of a restricted adapter.

| Result | Interpretation |
|---|---|
| VERIFIED_SUBSET and WP2_DIRECT | The archived source pair matches the reviewed scheduled driver. The metadata contains one image ID per named service. |
| VERIFIED_SUBSET and UNCLASSIFIED | The files match the run's own manifests but differ from the reviewed source pair. Inspect the difference locally. |
| INCOMPLETE_OR_MISMATCH | Required evidence is missing, ambiguous or inconsistent. Preserve the original files and investigate before claiming a match. |

### Current evidence

Only two fixed names in Docker project `ric-m2` are considered. The CLI is directed to the local Unix socket. It requests selected state, image, project, user declaration, privileged mode, read-only root and Docker network membership fields. The program saves image IDs in private JSON, discards network IDs after comparison and prints only categorical results. It does not request environment variables, key files, mount paths, command lines or application logs.

Image equality says nothing about writable layers, mounted code or scripts supplied at run time. A configured user is distinct from a measured process identity. A shared Docker network does not establish permitted traffic or access to credentials. An unavailable service, inaccessible daemon, rootless socket or unconfirmed project leaves the affected comparison unknown. The two inspections are sequential snapshots.

This review does not discover or certify a writer, a signing service or a reasoning process. The final isolation verdict stays UNVERIFIED. A later assessment needs an identified adapter revision, explicit role assignments and independent evidence of permitted and denied handoffs. Keep the private JSON and raw logs on the lab machine. Share only the printed summary.

### Laptop result

The [redacted review](../evidence/wp3_deployment_20261218.json) at `6f6d440` returned VERIFIED_SUBSET and WP2_DIRECT for both runs. The two services were running when inspected. Each service had the same image ID in both archives and at inspection. Both used the default user declaration, had privileged mode off, had a writable root filesystem and shared a recorded Docker network. These observations leave actual process privileges, permitted paths and key access unresolved. The laptop checked the prior WP7 manifest and its entries. The deployment manifest digest is transcribed from the terminal. Raw image IDs stay private.

## Process handoff

The [experiment](../experiments/wp3_handoff.py) separates a synthetic issuer from a local receipt recorder. It reuses the pinned reservation and release code. The parent creates fresh keys for the sensor, planner, critic, human and gate. It writes only their public keys to a per-scenario registry. A new interpreter receives a signed bundle on standard input. The trusted test supervisor selects logical times, interruption points and recovery outside that bundle. Both processes run under the same operating-system account. The parent can inspect and modify the temporary database. This is an explicit trust assumption.

| Scenario | Steps | Required observations |
|---|---:|---|
| Admission | 8 | Five invalid or out-of-scope requests leave the ledger empty. The last valid tick records one receipt. Replay and another request while pending leave the count at one. |
| Expiry | 1 | The capability expires between reservation and recording. The nonce stays consumed and the target remains PENDING with zero receipts. |
| Exit after reservation commit | 5 | The worker exits with code 81. Explicit restart handling moves PENDING to UNKNOWN. Repeated recovery, replay and a fresh request leave zero receipts. |
| Exit after receipt commit | 5 | The worker exits with code 82 before returning its decision. The same recovery sequence leaves one receipt. |

The parent reopens the database after every step and checks integrity, both targets, the exact ledger, the active owner and the receipt contents against the expected values. A separate signed request has a fresh nonce and a different run and quota. Its denial after recovery tests the state check independently of replay. Logical time is fixed per step. The supervisor explicitly invokes recovery after each simulated interruption. The test stops at UNKNOWN and does not authorise a return to VERIFIED.

The [reference report](../evidence/wp3_handoff_20261219.json) matched byte for byte over ten development executions with Python 3.12.16, SQLite 3.55.0 and cryptography 50.0.0. The 19 steps are dependent observations in four scenarios. Repetition checks reproducibility. No live radio, remote delivery, OS credential isolation or independent writer enforcement was tested.

### Laptop handoff replication

At `fa05565`, the [laptop](../evidence/wp3_handoff_laptop_20261219.json) generated three copies matching the development report. The two interruptions left different receipt counts but the same UNKNOWN state. The new test starts from that state on freshly generated fixtures.

## Checked recovery

The [reconciliation experiment](../experiments/wp3_reconcile.py) reuses the pinned worker and a fresh temporary SQLite database for each interruption. One worker exits immediately after reservation. The other exits after committing the receipt. The supervisor invokes the earlier restart handler in each case. A local receipt can establish neither the current quota nor whether the original operation completed remotely.

For this fixture the operator has selected a 100% baseline on cell-A. The harness supplies the observation, a qualification flag and distinct ephemeral observer and recovery keys. The observer signs the target, candidate, active nonce, version, policy, sample tick, quota and qualification flag. Recovery authority signs the exact read-back digest and validity interval. The supervisor supplies logical time and the restart tick outside the submitted events. No radio restoration occurs.

Under a SQLite write lock, the checker requires UNKNOWN, both signatures and an exact match with the active reservation. Sampling must follow restart, with age at most 100 ticks. Approval must follow or coincide with sampling, have a lifetime of at most 50 ticks and remain unexpired. The fixture permits only the qualified baseline. A different quota in one synthetic report cannot establish sustained divergence. It leaves this target UNKNOWN.

| Sequence positions | Input and expected change |
|---|---|
| 1–20 | Timing, scope, binding, version, quality, role, format and signature controls leave every checked row unchanged. |
| 21 | Accept the approved read-back, advance version 1 to 2, bound the lease by evidence and approval expiry, remove active ownership and append a recovery record. Preserve the consumed nonce and receipt history. |
| 22–24 | Refuse a repeated approval, a fresh capability reusing the old nonce and a fresh nonce with the prior version. |
| 25 | A fresh nonce with the current version permits a new local receipt and leaves the target PENDING. |

The harness reopens the database and checks integrity, both targets, ledger, ownership, receipts and the recovery record after every step. The [reference report](../evidence/wp3_reconcile_20261219.json) was byte-identical across ten development executions using Python 3.12.16, SQLite 3.55.0 and cryptography 50.0.0. Final cumulative receipt counts were one and two, respectively. Each sequence added exactly one new receipt.

Steps are dependent within each sequence. The harness controls both keys in one process under one account. It assumes a trusted clock, truthful observer, valid qualification flag and authorised recovery policy. Effective credential isolation, real observer behaviour, live recovery and R5 containment remain open.

### Recovery replication

At `0ae096b` the [laptop](../evidence/wp3_reconcile_laptop_20261219.json) matched all three recovery reports. Recovery advanced the version without recording a new request. Only the fresh version-2 request added a receipt. Final PENDING means the local request still awaits observation. The earlier 100% read-back was a supplied test input.

## Descriptor inheritance

This [offline experiment](../experiments/wp3_inheritance.py) asks which markers are usable through the four file descriptors a trusted launcher manages at process startup. The four markers represent privileged functions only. In particular, the planner and critic may have other identity material outside this test.

| Worker role | Issuance | Writing | Observation | Recovery |
|---|---|---|---|---|
| Orchestrator | Closed | Closed | Closed | Closed |
| Planner | Closed | Closed | Closed | Closed |
| Critic | Closed | Closed | Closed | Closed |
| Gate | Proof | Closed | Closed | Closed |
| Adapter | Closed | Proof | Closed | Closed |
| Observer | Closed | Closed | Proof | Closed |
| Recovery | Closed | Closed | Closed | Proof |

The parent creates four random 32-byte markers in a private temporary directory. It opens each file read-only, unlinks its name and keeps a descriptor that closes on execution by default. Each worker starts in a fresh interpreter with an explicit descriptor list, a minimal environment, and a fresh random challenge. It checks only the four assigned fixture slot numbers. It verifies object identity, size and access mode before reading. A proof requires a response matching the parent's HMAC for that marker and challenge. A closed slot requires EBADF. Other errors or incomplete responses interrupt evaluation. No marker or challenge response appears in the report.

All three arms use the same four objects within a run. The reference assigns one marker each to the gate, adapter, observer and recovery roles. Extra and missing counts compare each arm with that reference. The controls check that the procedure can observe both access and closure.

| Arm | Proofs | Closed | Extra | Missing |
|---|---:|---:|---:|---:|
| Shared, pass all four to every worker | 28 | 0 | 24 | 0 |
| Empty, pass none | 0 | 28 | 0 | 4 |
| Scoped, pass by role | 4 | 24 | 0 | 0 |

The [report](../evidence/wp3_inheritance_20261219.json) matched byte for byte across ten development executions on Linux x86-64 with Python 3.12.16. [Six tests](../experiments/test_wp3_inheritance.py) include an extra grant, a role swap that preserves the total, missing results, an invalid response and an inconclusive slot. Each matrix contains 28 dependent observations. Repetitions measure reproducibility.

All children run under the same account and the parent knows all markers. This new fixture does not wrap the original WP2 driver or the WP3 reconciliation code. It measures explicit inheritance at launch only. Alternate file access, service accounts, network authority, access to another process, live credentials, and exclusive E2 writing remain outside the result. The development host lacked the Linux Landlock interface. No filesystem confinement result is claimed.

### Laptop inheritance replication

The [laptop replication](../evidence/wp3_inheritance_laptop_20261219.json) at `5e8f413` matched the exact role assignments and all three matrices in three runs. Six test cases passed. The private manifest digest is consistent with reconstruction from the printed environment and test transcript, the published report and the generated summary. The original markers were unlinked before the worker started, so the inheritance test could not evaluate access by filename.

## Named files after launch

The [new launcher](../experiments/wp3_file_access.py) creates four disposable files in a new private directory. Their contents are their own fixed names. They represent the same issuance, writing, observation and recovery roles. Each file has mode 0600 and all workers run as its owner. No marker descriptor passes through exec. A fresh [worker](../experiments/wp3_file_worker.c) opens the names after launch. The test has no real key material, service calls or network access.

The baseline adds no rules. The empty and scoped workers apply Landlock read-file and write-file rules to themselves with no new privileges. The scoped worker grants read access to its single designated marker when the role has one. The other three roles get no grant. All rule setup handles close before measurement. The test attempts a content-checked read and an independent write-only open without creating, truncating or writing data. Only EACCES counts as denial. Unexpected errors, failure to apply restrictions or an unavailable kernel interface leave the measurement incomplete.

### Expected outcomes before laptop measurement

| Arm | Reads | Read denials | Write-only opens | Write-open denials |
|---|---:|---:|---:|---:|
| Baseline | 28 | 0 | 28 | 0 |
| Empty | 0 | 28 | 0 | 28 |
| Scoped | 4 | 24 | 0 | 28 |

Each row in the scoped output contains four read/open pairs in the order issue, write, observe, reconcile. A means allowed and D means denied. The adapter can read its writing marker but may not open it for writing. The checker compares exact role assignments, including the four expected grants from the descriptor matrix. The controls measure access in the same local setting. None of these counts is an estimate of production risk.

* MATCH requires all three matrices to match the contract and the marker contents to remain unchanged.
* MISMATCH identifies a measured discrepancy. Evaluation stops after the first discrepant arm.
* INCOMPLETE means a required observation is unavailable. INCONSISTENT means repeated reports differ. Preserve the outputs in either case.

Three development runs under Linux x86-64 produced the same [partial result](../evidence/wp3_file_access_development_20261219.json). The baseline allowed all 28 reads and all 28 write-only opens. ENOSYS prevented either restricted measurement. The [eight scoring tests](../experiments/test_wp3_file_access.py) use simulated responses and do not establish kernel enforcement.

This test covers two open modes on four ordinary files under a trusted launcher. It does not cover all filesystem operations, alternate communication paths or the running RIC. Live credential isolation and exclusive writer enforcement require independent deployment evidence.

### Laptop result on 19 December 2026

The [laptop report](../evidence/wp3_file_access_laptop_20261219.json) recorded Landlock ABI 4 and three identical runs matching the three expected matrices above. The orchestrator, planner and critic obtained no reads or write-only opens under the scoped policy. The four other roles each read exactly their designated marker. All eight simulated scoring tests passed separately. The development run remains incomplete on its own host.

Reconstruction used the printed scoped rows and the two uniform control totals. Reapplying the published scorer produced the same counts and exact-match flags. The local manifest includes the compiled worker and build log, so its full digest is reported from the console. The laptop replay verified that manifest, including the executable, and matched all three reports against the reconstruction without running the executable again. The three repetitions establish reproducibility on that host. They do not establish independent populations or credential isolation for deployed services.

### Offline reservation outcomes

The [replay](experiment-runbook.md#wp3-readback-replay) reproduced the frozen verdicts of all 100 commands. Each run supplies 49 adjacent pairs. These [laptop counts](../evidence/wp3_readback_laptop_20261219.json) use the observation of the first target to assess a synthetic reservation for its successor.

| Input to the monitor | Reserved | Stale | Blocked by state |
|---|---:|---:|---:|
| Masked as fresh VERIFIED | 98 | 0 | 0 |
| Original observation only | 0 | 97 | 1 |
| Refreshed, retaining unresolved prior state | 96 | 0 | 2 |

The previous observation ended 4751.149 to 4761.033 ms before the next request. The assumed 200 ms lease therefore expired in every pair. The no-refresh arm tests the expiry rule by construction.

Of 97 qualifying fresh windows, one followed an unresolved restoration (run 1, 34 to 35). A fresh match alone cannot authorise recovery. In run 2 the original 20% cap verified, but the new window before command 32 lacked slot coverage. Neither block demonstrates incorrect actuation. The archived writer issued both subsequent requests. The replay resets each database, so examining later pairs cannot establish how an actual gated sequence would have progressed.

### Window timing on the laptop

The [audit](../evidence/wp3_readback_timing_20261219.json) matched all 294 decisions at the original 50 ms allowance. Moving the two bins changes which slots they include. Only the second run's transition from 20% to 75% changed eligibility.

| Lead (ms) | Run 1 eligible | Run 2 eligible | Total | Run 2 slots before command 32 |
|---:|---:|---:|---:|---:|
| 0 | 48/49 | 49/49 | 97/98 | 60, 77 |
| 25 | 48/49 | 49/49 | 97/98 | 53, 74 |
| 50 (reference) | 48/49 | 48/49 | 96/98 | 47, 65 |
| 75 | 48/49 | 48/49 | 96/98 | 39, 60 |
| 100 | 48/49 | 48/49 | 96/98 | 31, 60 |
| 150 | 48/49 | 48/49 | 96/98 | 36, 47 |

At 50 ms both bins reached 10 PRBs and source demand exceeded 34 Mbit/s. The UE received 2.784 and 4.032 Mbit/s. The first bin fell three slots short. The same pair in run 1 had 96 slots in each bin. Conversely, run 1 command 34 had originally scored 48 and 55 slots. The recent counts of 86 and 84 qualified but could not clear that earlier UNKNOWN. Run 2 qualified at both checks.

The 588 evaluations reuse 98 pairs and share samples across leads. No divergence flag appeared. The zero-lead setting allows no time to compute a decision. Retain the 50 ms reference. Neither the gain of one eligible pair nor the absence of flags establishes online safety, processing capacity or detection sensitivity.
