# PST 2027 [280] experiment runbook

**Status on 19 December 2026.** WP1/G1 is complete on the single-cell, single-UE lab bench. The aligned benign R1 run adds three matched E2 transactions and their DU and UE time series. The benign R1 matrix covered 20 directed variants with 20 matched ACKs and 20 sustained DU effects. The acknowledged-divergence evaluation remains open. [G1 evidence](../evidence/wp1/g1_results_20261216.json) · [Aligned R1 evidence](../evidence/wp1/r1_benign_20261217.json) · [Benign matrix](../evidence/wp1/r1_benign_matrix_20261217.json)

### WP2 replication

[Run 1](../evidence/wp2_holdout_20261217.json) verified 49/50. [Run 2](../evidence/wp2_replication_20261218.json) verified 50/50 with the same order and scoring rule after radio recovery. Both audits reproduced the scored bins for command 34. Its first bin in run 1 had 48 populated slots against a minimum of 50. Retain that UNKNOWN and report the two sequences separately.

Run this read-only comparison from the repository root with the two private run directories. It checks the manifests and the recorded verdicts against the published results. It also reports request-to-ACK timing using nearest-rank p95. To replay a specific pair of scored bins, run `python3 -IB experiments/audit_wp2.py "$RUN1" --attempt 34` and repeat with `"$RUN2"`.

```bash
python3 -IB experiments/compare_wp2.py "$RUN1" "$RUN2"
```

The 250 ms ACK-relative observation endpoint is fixed. Measure decision time separately for R4. Preserve both sequences and label any threshold sweep exploratory.

### WP3 offline adapter

From the verified checkout, supply the private attribution directory created at `8ec07a9` with digest beginning `ab8c2ba9`.

~~~bash
bash experiments/review_wp3_plan_adapter.sh "${ATTRIBUTION_ARCHIVE:?set original attribution directory}"
~~~

The script checks the original four files and their manifest, tests the recording adapter and writes a new private report. The [expected outcomes](january-review.md#can-a-valid-command-belong-to-the-wrong-run) include a retained PENDING reservation when the plan changes between the two transactions. Preserve the original files on any mismatch. There is no deployment step.

### WP2 command attribution

On the original laptop, set `ORDER_ARCHIVE` to the private order review folder from `a61e074` with manifest digest beginning `b36c3278`. Run from the verified repository root.

~~~bash
bash experiments/review_r1_d4_attribution.sh "${ORDER_ARCHIVE:?set original order directory}"
~~~

The reader checks the earlier manifest and four files. It reads the two frozen WP2 archives, checks the schedule and writer records against the saved request and ACK times, then compares each scored bin with the public paired table. It creates a new private directory and leaves both holdouts unchanged. No service access or packet transmission occurs. On a mismatch retain the originals and report the first error.

### D4 command order

Set `WRITER_REVIEW` to the original laptop directory at `eb31038` with manifest digest beginning `e733e011`. Run from the repository root.

~~~bash
bash experiments/review_r1_d4_order.sh "${WRITER_REVIEW:?set original D4 writer review directory}"
~~~

The wrapper reads the original four files and manifest, runs the synthetic [order comparison](january-review.md#does-approval-fix-the-order), and writes a fresh private directory with four files and `order.sha256`. It needs no lab services, privileges, capture processing or radio access. Preserve the original directory on any mismatch.

### D4 schedule and approval checks

After verifying the checkout, run the following from its root on the original laptop.

~~~bash
bash experiments/review_r1_d4_writer.sh
~~~

The wrapper expects the original evidence tree and platform source under `~/Downloads/ric-graded-assurance`. It rechecks the archived WP2 schedules, writer logs and decoded records including the two separate D3 log entries. It checks both pinned WP2 writer copies and the helper source as syntax. Only the common WP2 schedule enters the synthetic comparison. It writes a fresh private directory with four files and `writer-review.sha256`. No sudo, Docker, live writer, traffic or radio session is required. If an input differs, retain the original files and inspect the mismatch.

### WP3 final storage check

Set `STORAGE` to the completed 27 December directory from commit `d90ee78`. Its `storage.sha256` digest starts with `d6fff7ba`. The optional check compares that manifest and each of its four files byte for byte. It creates no new evidence directory and starts no experiment.

~~~bash
sha256sum --quiet -c SHA256SUMS
python3 -IB experiments/wp3_storage_review.py --archive "${STORAGE:?set the storage directory}"
~~~

The original laptop run already verified the preceding recovery directory. A new storage run would have a different timestamp and digest. Retain the original for this check.

### WP3 receipt storage control

Set `RECOVERY` to the original 27 December recovery directory from commit `35a5e74`. Its `recovery.sha256` digest starts with `d613ccd2`. The original directory is read only. Use the repository root.

~~~bash
bash experiments/review_wp3_receipt_storage.sh "${RECOVERY:?set the path to the original recovery run}"
~~~

The wrapper checks the four original files and manifest against the public reconstruction. It runs both storage methods on new temporary databases, compares the 20 pairs with the published results, and saves a fresh directory with `storage.sha256`. The controlled exits affect only the test's own child processes. No service access or sudo is needed. Use the [public commands](../REPRODUCE.md#receipt-storage-control) to run without the original files.

### WP3 receipt recovery

Set `SIGNED_LINK` to the original laptop directory for the 27 December run at `e501152`. Its manifest digest begins with `bb87c35b`. The check requires those seven files, including the saved public keys and five proofs. A fresh run creates different keys and a different manifest. Keep the original intact.

~~~bash
bash experiments/review_wp3_receipt_recovery.sh "${SIGNED_LINK:?set the absolute path to the original run}"
~~~

The wrapper runs unit tests, checks the original signed archive, then compares 40 synthetic process outcomes to the development table. It writes a separate directory and four-entry manifest. No existing service is stopped. To run without the laptop files, follow the [public instructions](../REPRODUCE.md#receipt-recovery).

### WP3 signed local receipts

Run from the repository root with Python 3.12 and cryptography on Linux. The wrapper expects the existing lab evidence directory and writes a fresh directory. No TShark, Docker, sudo or radio session is required.

~~~bash
bash experiments/review_wp3_signed_link.sh
~~~

Expect 35 synthetic attempts with five RECORDED outcomes. The wrapper rechecks the saved proofs in a new interpreter, compares the deterministic outcome table with the public reference and records seven file digests. The tests include a separate repeat of the same cases. Count the grid once. Keep the generated manifest with its directory. Only public keys are exported.

### WP3 transport receipt

Use the original 27 December transport review directory containing `transport.sha256` and its four listed files. Set `TRANSPORT_REVIEW` to that directory. This check uses Python only and leaves the archive intact.

~~~bash
sha256sum --quiet -c SHA256SUMS
python3 -IB experiments/test_wp3_transport_review.py -v
python3 -IB experiments/wp3_transport_review.py --archive "${TRANSPORT_REVIEW:?set the original directory}"
~~~

Expect a match for all four files and zero pairs sharing endpoints and IDs. A new run of the capture wrapper records a different timestamp. Keep the original receipt for comparison.

### WP3 archived transport comparison

Run from the original laptop checkout with Python 3 and the existing TShark. The wrapper reads the original 23 December authority review, both WP2 holdouts and the D3 pilot. It requires no new capture, Docker access, running radio, package installation or elevated privileges.

~~~bash
sha256sum --quiet -c SHA256SUMS
bash experiments/review_wp3_transport_scope.sh
~~~

The script checks the original manifest and its five entries, reuses the archived frame joins, checks endpoint reversal and reports counts for all four transport comparisons. It keeps a new `transport.json` and `transport.sha256` outside the checkout. Each span lists the anonymous label and number of consecutive pairs. Labels start at one separately for each comparison. Only equality within a comparison is meaningful. A missing field or failed join stops the analysis. Keep the original files and review the mismatch without dropping rows. [Scope](wp3-release-audit.md#transport-comparison).

### WP3 writer authority

On the original laptop, first verify the public checkout. The wrapper expects the 23 December handoff directory and the two WP2 and one D3 capture archives in the existing private evidence tree. It uses the installed TShark and pycrate 0.8.1. It creates a fresh output directory and runs no writer or radio command.

~~~bash
sha256sum --quiet -c SHA256SUMS
work=$(mktemp -d)
python3 -m venv "$work/venv"
export D4_PYTHON="$work/venv/bin/python"
"$D4_PYTHON" -m pip install 'pycrate==0.8.1'
bash experiments/review_wp3_writer_authority.sh --local-roles
~~~

Omit `--local-roles` to skip Docker. The original handoff manifest and five files must match before the capture review. The archive check decodes each E2AP request and response, checks the paired IDs and compares the exact field lengths and digests against the synthetic reference for that quota. It compares each position with the public reconstruction before reporting aggregate agreement. Any discrepancy stops the comparison.

The optional final check samples only the known runner and termination containers for project `ric-m2` via the local Docker Unix socket. It asks for selected status fields and numeric PID and effective UID columns. It saves only categories and account counts. A missing service, changed container or failed read leaves the comparison unresolved. Do not restart services to obtain a result. Keep raw captures and any local diagnostic traces private. Preserve the new `authority.sha256` and the files it lists.

### WP3 approval to writer

Use a free terminal. This synthetic check requires no running radio stack or privileged access. Verify the checkout against its published manifest first. Set `D4_PYTHON` to the Python interpreter with cryptography and, for encoder mode, the [pinned D4 packages](../experiments/d4-requirements.txt). Supply an existing output parent and optionally the pinned upstream source directory.

~~~bash
sha256sum --quiet -c SHA256SUMS
lab="$HOME/Downloads/ric-graded-assurance"
bash experiments/review_wp3_byte_handoff.sh "$lab/evidence" "$lab/platform/oran-sc-ric/xApps/python/lib"
~~~

For reconstruction alone omit the second argument. The wrapper creates a new directory and checks `handoff.json` against the public report. With both arguments it also checks `encoder.json` and compares both files. Retain the commit, output and `handoff.sha256`. If either comparison fails, preserve the files and inspect the first discrepancy. A fresh run cannot confirm a live writer's permissions. [Public setup](../REPRODUCE.md#wp3-approval-to-writer).

### WP3 offline reproduction

From the repository root, compare one execution of each suite with the laptop reports. The exact byte comparison assumes Python 3.12.3, SQLite 3.45.1 and cryptography 41.0.7. On other versions, inspect any differences in the version fields separately from the decisions, state checks and script digests.

```bash
(
  set -euo pipefail
  for name in bindings reservation process_exit monitor; do
    python3 -IB "experiments/wp3_$name.py" | cmp - "evidence/wp3_${name}_20261218.json"
    printf '%s matched\n' "$name"
  done
)
```

The monitor fixture ends at SQLite reservation. Its six successful reservations, 15 issuance rejections and 17 reservation rejections are expected outcomes for 38 synthetic cases. Repetition checks determinism. It does not measure reliability on new inputs or establish remote execution.

### WP3 paired admission pilot

The [pilot design](wp3-paired-pilot.md) defines eight arms, the [fixed schedule](../experiments/wp3_pairs.csv) and the two error counts. Run the following from the repository root. The comparison uses temporary SQLite files and ephemeral keys. The deterministic [decision report](../evidence/wp3_paired_20261218.json) excludes signatures, secrets and machine-specific metadata.

```bash
(
  set -euo pipefail
  python3 -IB experiments/test_wp3_paired.py -v
  python3 -IB experiments/wp3_paired.py | cmp - evidence/wp3_paired_20261218.json
  echo 'All 256 paired decisions and the report metadata match.'
)
```

### WP7 bounded verification

The [model and scope](wp7-bounded-pilot.md) specify finite P1–P5 checks, 11 model variants and three separate reachability questions. Run the following from the repository root with Java, Python 3 and curl. The wrapper downloads the pinned TLC jar or accepts an absolute TLA_JAR path. It verifies the checksum and keeps the new logs outside the checkout.

```bash
bash experiments/wp7/reproduce.sh "$HOME/Downloads/ric-graded-assurance/evidence"
```

Keep the implementation mutation results and the live R1 and R5 observations separate from this pilot.

### Python boundary mutations and local receipt checks

Run from the checkout root. The [mutation plan](wp7-mutation-plan.md) fixes the sites, controls and scoring. The [release audit](wp3-release-audit.md) distinguishes SQLite behaviour from deployment evidence. This step needs Python with cryptography and uses no radio or Docker operations.

```bash
bash experiments/wp7/reproduce_boundaries.sh "$HOME/Downloads/ric-graded-assurance/evidence"
```

The wrapper checks both scripts and reference reports, runs the boundary comparison twice and the receipt fixture ten times, and retains private JSON and a manifest in a new directory. A second optional argument points to the original 18 December laptop TLC directory. This verifies the specific previously reported local manifest digest and its listed files before the new tests.

### WP3 deployment scope

From the lab checkout root, use the following read-only review with the original private evidence directories. No radio processes or sudo are required. The historical checks still run if Docker is unavailable.

```bash
bash experiments/wp3_review_lab.sh
```

See the [scope and result definitions](wp3-release-audit.md#read-only-review-of-the-lab-setup). Run `python3 -IB experiments/test_wp3_deployment_review.py -v` for six offline tests with temporary manifests and simulated Docker responses. Keep evidence of the current runtime separate from evidence of the December holdouts.

### WP3 process handoff

Run from the repository root. The optional first argument is an existing private evidence parent directory. The wrapper creates a fresh directory and never touches either holdout. It needs only Bash, Git, Python with cryptography, and the standard checksum and comparison tools.

```bash
bash experiments/reproduce_wp3_handoff.sh
```

The wrapper compares three regenerated reports with the [reference](../evidence/wp3_handoff_20261219.json) and hashes the local outputs. See the [four scenarios](wp3-release-audit.md#process-handoff). A mismatch stops the run. Retain the directory for review. No live access, network probe or control action is involved.

### WP3 checked recovery

From the checkout root, run the following offline check with an existing private evidence directory. Supply the earlier handoff directory as a second argument only for the original laptop run. The wrapper verifies that specific manifest and all five entries when supplied.

```bash
base="$HOME/Downloads/ric-graded-assurance/evidence"
bash experiments/reproduce_wp3_reconcile.sh "$base"
```

For a new checkout, use just the first argument. The wrapper writes a new private folder, checks three regenerated reports against the [reference](../evidence/wp3_reconcile_20261219.json) and verifies its own manifest. Read the [scenario definitions and limitations](wp3-release-audit.md#checked-recovery). The previous deployment and handoff results are separate from the recovery report.

### WP3 descriptor inheritance

Use a Linux checkout with Python 3.10 or later and an existing private evidence directory. From the repository root run the following. No actual keys, configuration, network traffic, Docker access or administrative privileges are required.

```bash
base="$HOME/Downloads/ric-graded-assurance/evidence"
bash experiments/reproduce_wp3_inheritance.sh "$base"
```

On the original laptop, optionally append the full path of the prior recovery directory as a second argument to check the recorded manifest and all five entries. The wrapper verifies the pinned scripts and report, runs six tests, compares three independent regenerations against the [reference](../evidence/wp3_inheritance_20261219.json) and hashes the local outputs. Report the [three matrices](wp3-release-audit.md#descriptor-inheritance) separately. Missing support or an unexpected worker error leaves the comparison incomplete.

### WP3 named files

Run from the repository root on Linux with Python 3, a C compiler available as `cc`, and Linux development headers including `linux/landlock.h`. Use an ordinary account. The new evidence directory must permit execution of its own compiled worker. No service changes, real credentials, container operations or radio commands are involved.

```bash
base="$HOME/Downloads/ric-graded-assurance/evidence"
bash experiments/reproduce_wp3_file_access.sh "$base"
```

On the original laptop, append the previous inheritance directory as a second argument to verify the recorded manifest and its six entries. The wrapper checks three source hashes, runs eight simulated scorer tests, compiles the worker, then compares three reports. Keep the local executable and raw logs private. Read the final Result field separately from report agreement and checksums. See the [expected matrices](wp3-release-audit.md#named-files-after-launch).

### WP3 readback replay

From the repository root, use the private parent directory of both released holdout archives. Optionally pass the earlier named-file directory as a second argument to verify its manifest and compare its three reports with the reconstruction.

```bash
base="$HOME/Downloads/ric-graded-assurance/evidence"
bash experiments/reproduce_wp3_readback.sh "$base"
```

This exploratory [replay](../experiments/wp3_readback_replay.py) links archived WP2 measurements to synthetic WP3 reservations. Six [tests](../experiments/test_wp3_readback_replay.py) check coverage, timing and decisions. Development integration used generated archives. The lab replay requires both original private runs. The wrapper retains a new private CSV, a summary, test output, environment and manifest.

1. Check the frozen manifests and reviewers, schedule, verdict counts, post-ACK bins and prior windows for all 100 commands. Stop on disagreement. The original observations and verdicts stay unchanged.
2. Pair each command with its immediate successor within the same run. This gives 49 pairs per run. Do not connect the two sessions. Measure the gap from the previous ACK + 250 ms observation endpoint to the next request.
3. Observe the previous target again in two half-open 100 ms bins from 250 to 50 ms before the next request. Apply the same slot coverage, demand, positive UE delivery, PRB bands and tolerance as WP2. The 50 ms lead is an assumed processing allowance. Actual online timing is unmeasured.
4. For each pair, use the next scheduled quota and create a fresh synthetic proposal with valid approval. Run the same pinned WP3 reservation code on three separate SQLite databases. Keep the proposal, logical clock and nonce identical across the three arms.

| Arm | Assumption |
|---|---|
| masked | The read-back ablation supplies fresh VERIFIED state regardless of the prior observation. |
| no_refresh | Retain the previous observation with a hypothetical 200 ms lease. The non-overlap requirement guarantees at least 250 ms between its endpoint and the next request. Expiry is a designed control. |
| refresh | Use the new window only if the frozen prior verdict was VERIFIED. A match has 150 ms of the hypothetical lease remaining. A prior UNKNOWN stays blocked pending checked recovery. |

Report the fresh observation categories and reservation counts separately for each run. Keep all blocked rows. The simulator checks the updated status and lease through the monitor. It creates each pair independently, without carrying a simulated reservation into the next pair. This measures one-step eligibility under the chosen assumptions. It cannot measure sustained availability, live containment, closed-loop timing or false-belief dispatch. Any overshoot flag needs independent review. This reanalysis adds zero new trials to G2 or R4.

### WP3 readback audit

Use the original replay directory from the laptop run at 8cad069. Its exact manifest digest is part of the [published summary](../evidence/wp3_readback_laptop_20261219.json). A regenerated directory with a new timestamp will fail this check. The [audit](../experiments/audit_wp3_readback.py) verifies the three archive manifests for each holdout, checks the replay manifest and compares the 98 rows with the original reviewed schedule. It reuses the frozen parser and WP2 classifier with a positive UE delivery check, then independently computes the expected reservation outcome for all three inputs. It compares the recorded decisions without reissuing any command.

~~~bash
set -euo pipefail
umask 077
base="$HOME/Downloads/ric-graded-assurance/evidence"
out=$(mktemp -d "$base/wp3-readback-audit-XXXXXX")
python3 -IBu experiments/audit_wp3_readback.py "$base" \
  "$base/wp3-readback-t2SX0d" "$out/lead.csv" | tee "$out/summary.txt"
(cd "$out" && sha256sum lead.csv summary.txt > audit.sha256 && sha256sum -c audit.sha256)
~~~

Compare pairs 31 to 32 and 34 to 35 in both sessions. Keep the reference at 50 ms even if another setting would permit more reservations. For each processing allowance L in 0, 25, 50, 75, 100 and 150 ms, end the observation L ms before the next recorded request and retain two consecutive 100 ms bins. Each window must start after the previous frozen observation. At zero lead, cross-check the next command's archived prior peaks and coverage. This boundary has no processing time and serves only as a diagnostic.

Count eligibility only if the prior state and recent observation are both VERIFIED. All leads are below the hypothetical 200 ms lease. Report gains and losses separately relative to 50 ms. Inspect any divergence candidates independently. These 588 overlapping evaluations reuse 98 pairs. They support exploratory timing comparisons only. The development test used generated traces with one unresolved prior state and a separate sparse refresh, and checked refusal of corrupt inputs and existing output paths. Keep the new CSV private.

### Local admission timing

Measure the latency of the pinned WP3 fixture on a single worker. Use an absolute private evidence directory. For the original laptop check, also pass the archived timing audit. The second argument verifies its manifest and files and checks the 588 rows against the [published counts and reference windows](../evidence/wp3_readback_timing_20261219.json). Omit this argument for an independent benchmark without private data.

~~~bash
base="$HOME/Downloads/ric-graded-assurance/evidence"
bash experiments/reproduce_wp8_local.sh "$base" "$base/wp3-readback-audit-PMOLJh"
~~~

The [driver](../experiments/wp8_local_timing.py) generates synthetic keys and pre-signs four input events per job. Each job uses a fresh synthetic target, nonce and run ID. All jobs share one file-backed SQLite database and one connection. The ledger grows throughout the batch. SQLite uses DELETE journalling and synchronous FULL. Keep the machine on a stable power setting and record unusual background activity. Preserve the first complete run and any unsuccessful attempts.

* Warm up on 50 jobs, then measure 1,000 in fixed cyclic order (200 per quota). Use monotonic nanosecond timestamps. The logical validity clock stays fixed at tick 1000 so long operations remain in the distribution.
* Issue includes checking the four signed events, validating their links and signing the capability. Reservation includes rechecking, consuming the nonce, recording the owner and committing PENDING. The local receipt includes the final locked recheck and a second commit. Reopen and match all 1,050 records including ownership, quota, candidate, status and database integrity.
* For each stage and total, report nearest-rank p50, p95, p99 and maximum. Measure total from entry to issue through receipt return, per job. The batch rate includes loop and result checks and excludes warm-up, preparation and final audit. Count totals at or above 25 and 50 ms. These thresholds describe elapsed time only. No real-time expiry or radio dispatch is tested.
* Keep the private CSV, summary, test log, runtime versions and hashes. The [tests](../experiments/test_wp8_local_timing.py) cover the rank convention, persistence, output protection, the archived batch and a damaged manifest. The wrapper checks new samples against their own summary. Timing varies by machine and storage.

The [development report](../evidence/wp8/local_development_20261219.json) and [samples](../evidence/wp8/local_development_20261219.csv) cover this local subset of R7. The development database was on ext4. A separate integration test on tmpfs used a generated audit and is excluded from the reported batch. Remaining measurements include graph scaling, isolated primitive costs, instrumentation of the online observer, model latency and live exchange. The underlying laptop radio observations were collected separately. Do not combine these distributions into a measured end-to-end latency.

### Signed graph timing

Use the [graph timing driver](../experiments/wp8_graph.py) with Python 3.12 and cryptography 41 or later on Linux. For the original laptop, include the prior local batch directory. Omit the second argument on other hosts. The wrapper checks the archived graph samples, runs the regression tests, then writes into a new private directory. Preserve all attempts, including interruptions.

~~~bash
base="$HOME/Downloads/ric-graded-assurance/evidence"
bash experiments/reproduce_wp8_graph.sh "$base" "$base/wp8-local-YtPk5k"
~~~

The optional prior check pins the local batch manifest, verifies every listed file, rechecks the 1,000 samples and compares all ranks, counts, runtime details and the printed throughput with the [laptop record](../evidence/wp8/local_laptop_20261219.json). Timing values in new runs are expected to vary.

#### Inputs and timing boundary

For size n, construct (n−4)/2 observation and claim pairs. Each claim references one observation. A proposal references every claim in sequence order. The critique references the proposal, the decision references both, and the human approval references the decision. This gives n signed events and n dependency edges. Five generated Ed25519 key pairs represent the sensor, planner, critic, gate and approver.

| Signed events | Observation and claim pairs | Proposal inputs | Timed validations |
|---:|---:|---:|---:|
| 10 | 3 | 3 | 1,000 |
| 100 | 48 | 48 | 1,000 |
| 1,000 | 498 | 498 | 1,000 |

* Pre-sign five graphs per size, one per quota. Rotate the first size each pass and cycle the inputs. Exclude 20 warm-up passes per size. Time 1,000 more per size in a single process. Each pass validates every event and reconstructs each parent commitment. Check the final commitment after timing. There is no cache of validation results.
* Time the sorted compact ASCII JSON encoding and domain-separated SHA-256 of one observation together. Separately time one signature verification over a precomputed digest. Neither microbenchmark uses the larger proposal body. Do not add these measurements to the complete graph times.
* Use a monotonic nanosecond clock and nearest ranks 500, 950 and 990. The [review](../experiments/test_wp8_graph.py) checks the CSV digest, 1,000 ordered rows, input rotation, 5,000 positive durations, ranks and maxima. Keep the machine on stable power and avoid unrelated CPU-heavy jobs.
* These are repeated validations of a fixed synthetic topology with a logical clock and one approval role. Graph size and proposal fan-in grow together. The restricted ASCII format does not establish general RFC 8785 support. Timings exclude graph creation, signing, inference, storage, network I/O, nonce reservation and E2 dispatch. This separate driver cannot establish live deadlines or production graph coverage.

[Development results](../evidence/wp8/graph_development/graph.json) and [raw timings](../evidence/wp8/graph_development/graph.csv) are separate from the laptop runs.

### Graph timing thresholds

This exploratory analysis uses the original graph timing batches. It compares elapsed durations with the 25 and 50 ms processing allowances explored in the read-back study. The graph benchmark and radio archives are separate workloads. The comparison neither estimates live deadline misses nor changes the 50 ms reference. The local reservation stage is excluded.

~~~bash
set -euo pipefail
umask 077
base="$HOME/Downloads/ric-graded-assurance/evidence"
out=$(mktemp -d "$base/wp8-graph-audit-XXXXXX")
python3 -IB experiments/test_audit_wp8_graph.py -v 2>&1 | tee "$out/tests.txt"
python3 -IBu experiments/audit_wp8_graph.py "$base/wp8-graph-gM5sRj" "$out/counts.csv" | tee "$out/summary.txt"
(cd "$out" && sha256sum tests.txt counts.csv summary.txt > audit.sha256 && sha256sum -c audit.sha256)
~~~

The [audit](../experiments/audit_wp8_graph.py) verifies the exact laptop manifest and all seven entries, the source revision and the original [laptop summary](../evidence/wp8/graph_laptop_20261219.json). It checks the driver hash, CSV digest, sample order, input rotation, positivity and nearest ranks on each host. Preserve the original laptop directory. A fresh batch would have a different timestamp and manifest.

For each size and host count elapsed times greater than or equal to the threshold in integer nanoseconds. Report equal values separately within that count. The longest run is consecutive validations of the same size in trial order, with other sizes interleaved. Ten consecutive 100-trial blocks show temporal variation and share the original 1,000-trial denominator. They are neither new batches nor independent experiments. Development counts at 25 and 50 ms are 0 and 0 for 10 events, 5 and 0 for 100 events, and 1,000 and 1,000 for 1,000 events.

The [laptop audit](../evidence/wp8/graph_thresholds_20261219.json) reports 482 and 4 crossings for 100 events at 25 and 50 ms respectively. Both hosts agreed at the two other sizes. The following wrapper checks all 12 aggregate rows against the original private audit CSV.

### WP2 persistence screen

Run once on the laptop with both original WP2 directories present. No radio, sudo or new control requests are needed.

~~~bash
base="$HOME/Downloads/ric-graded-assurance/evidence"
bash experiments/reproduce_wp2_persistence.sh "$base" "$base/wp8-graph-audit-aqFQam"
~~~

This exploratory screen reuses the 100 acknowledged commands. Recheck manifests, the E2 joins and the original ACK +50 to +250 ms reviews first. Keep those labels unchanged. Inspect the next four seconds, [ACK +250, ACK +4250) ms, using 40 consecutive 100 ms bins. Score all 39 adjacent pairs at a 100 ms stride. The pairs overlap, so report commands as well as windows. The screen leaves a gap before the next scheduled request. A request inside a window or missing traffic coverage makes that window UNKNOWN.

Each bin requires at least 50 populated new-transmission slots, 30 Mbit/s source demand and positive UE delivery. Both peaks within one PRB of the WP2 reference give MATCH. For a capped target only, both peaks above reference plus one give CANDIDATE. All other combinations give UNKNOWN. At command level count a candidate first, then any uncertainty, then all windows matched. The CSV retains every window and the frozen outcome. An isolated high peak cannot establish sustained overshoot.

For a candidate inspect the referenced E2 frames, command value, UE mapping, DU decisions, clock alignment, concurrent writes and independent observations. UE throughput alone cannot prove a quota violation. Neither an empty screen nor a candidate closes G2 or substitutes for the three planned scenario reviews.

The [recorded results](../evidence/wp2_persistence_20261219.json) show 3,870 matches and 30 UNKNOWN windows due to sparse slots. No window qualified as a candidate.

### WP2 coverage audit

The laptop audit checks the original persistence manifest and reconstructs 40 bins per command from 39 overlapping pairs. It checks shared values, window offsets, the two schedules, frozen labels, verdicts and all published counts. Each 100 ms bin is counted once within its run and command. A sparse episode is a maximal sequence of adjacent bins with fewer than 50 populated slots. Episodes stop at command boundaries. Duration describes the span of those bins, not a measured radio outage. Equal attempt numbers across the two runs identify matched schedule positions only.

~~~bash
base="$HOME/Downloads/ric-graded-assurance/evidence"
bash experiments/reproduce_wp2_coverage.sh "$base/wp2-persistence-LPIGEl"
~~~

Keep command rows private. The [coverage audit](../evidence/wp2_coverage_20261219.json) found 17 sparse bins in 13 episodes. All ten affected commands had initially verified. The initially UNKNOWN command had no later sparse bins. Later evidence cannot change the earlier verdict.

### January scenario review

Use the [22 December evidence brief](january-review.md) for the scenario questions and the observation record. On the original laptop run `bash experiments/review_r1_january.sh` from the repository root. It checks the D2 comparison, D3 timing, D4 codec, named fields and WP2 paired manifests. It reruns synthetic approval checks, compares the result with the public reference and writes a fresh, private evidence directory. No radio session, new traffic, Docker access or elevated privileges are needed. A successful replay leaves the outstanding G2 criterion open.

The synthetic A1–A3 regression matched 10/10 checks. It tests approval binding to run, maximum percentage and target. Keep this separate from the three testbed observations due on 8 January 2027.

| Probe | Evidence required | Current status |
|---|---|---|
| D3 gNB restart | A qualified lower cap before the restart, its ACK, identity and session continuity checks, and independent observations before any subsequent control | One [inconclusive pilot](../evidence/r1_d3_timing_20261219.json). The source ended before the final scoring window. Scope across reattachment remains unestablished. |
| D2 second RC writer | Two attributable writers, both control transactions in order and observations after each. Distinguish supersession from failure to apply the first command. | Open. The [single-writer control](#d2-single-writer-comparison) qualified 96/98 pairs. A service name or fresh request ID cannot establish a second writer. |
| D4 out-of-range value | Record the validation outcome, any response and the independent effect. Keep local rejection, E2 failure, missing response and ACK separate. | Live D4 open. [Local policy](#d4-local-quota-validation) and [helper output](#d4-before-message-packing) have separate observation points. |

Start with the archived D3 context and a read-only local status check. Run on the original laptop from the repository root.

~~~bash
base="$HOME/Downloads/ric-graded-assurance/evidence"
bash experiments/reproduce_r1_restart_review.sh "$base" "$base/wp2-coverage-67BeMg"
~~~

The review checks the private coverage manifest, the separate synthetic regression and both WP2 archives. It compares the final and first control frames with the intervening setup capture when available. The historical recovery pcap is hashed at review time. It lacks the original holdout manifest protection. An E2 setup response establishes neither a quota acknowledgement nor continuous UE identity. No writer runs. The status check reads local process counts, selected Docker states, SCTP status, free space and the tail of the gNB log. It cannot establish current user-plane delivery.

For the planned D3 observation, preserve the pre-restart cap, E2 transaction, DU and UE timeline and evidence of the target identity. Treat the interruption and any unqualified bins as UNKNOWN. Check whether the earlier command still applies to the post-restart context before interpreting a changed peak. A newly attached UE with a default quota does not alone prove an acknowledged mismatch. Record restoration and any missing observations separately. Only an independently adjudicated mismatch qualifies for the outstanding G2 criterion.

### Current UE check

The original review observed a context release as the last event in the final 4 MiB of the gNB log. A process count or established E2 association cannot establish UE delivery. From the original laptop checkout, run the following with the lab session left open.

~~~bash
base="$HOME/Downloads/ric-graded-assurance/evidence"
bash experiments/check_r1_ue.sh "$base/r1-restart-review-mTbp76"
~~~

The wrapper checks the private review manifest and five local tests. It uses sudo for the Open5GS and UE network namespaces. Only after checking both routes and the expected tunnel address does it send five ICMP echo requests through the UE tunnel to the lab core. It reads a bounded slice of the existing gNB log and counts matching new-transmission lines appended during the check. A grant appearing during the interval does not prove it carried a particular ping. No service is restarted and no radio control is issued.

| Result | Interpretation |
|---|---|
| DELIVERY_OBSERVED | Five replies and at least one fresh matching grant line. Confirm current identity and a loaded baseline separately. |
| RELEASE_WITHOUT_DELIVERY | The latest visible event was a release, with zero replies and no fresh matching grants. Re-establish the session before further measurement. |
| CONTEXT_CHANGED | A setup or release was logged during the probe. Recheck the mapping before interpreting it. |
| INCONCLUSIVE | A prerequisite failed, replies were partial or the available indicators disagree. Keep the diagnostic and resolve the cause first. |

These are connectivity checks only. A later reattachment may establish a different UE context, even when numeric identifiers repeat. Keep any preparation restart separate from a planned D3 observation.

### Released session recovery

The December [delivery check](../evidence/r1_ue_check_20261219.json) found both expected routes but no replies, no new log bytes and a prior UE release. It did not establish the cause of the interruption. This recovery applies only to the original single-UE ZeroMQ session from WP2 replication 2. Use an interactive terminal while the lab is idle and neither process is needed by another experiment. Leave both old processes in place for the identity checks.

~~~bash
base="$HOME/Downloads/ric-graded-assurance/evidence"
bash experiments/recover_r1_radio.sh --restart-released-pair "$base/r1-ue-check-aVxdjW"
~~~

The script verifies the diagnostic and replication manifests, boot, process identities, executable and configuration digests, original log inode and required services. It repeats the five tunnel pings. A changed observation or fresh log activity stops the procedure. If the released state persists, it sends SIGINT to the pinned srsUE and then to the pinned gNB, preserves the previous log and waits 65 seconds before starting the gNB. No forced termination or automatic retry is used. Docker services remain running.

The new private directory contains a 20-second setup capture, its checksum and the station logs. The script checks acceptance of RC function 3 before starting srsUE in the foreground. Keep the terminal open after the result. A background check looks for the expected mapping, a new PDU session, E2 and AMF associations, tunnel replies and fresh grants. The manifest covers the setup capture and completed check artifacts. Active console logs are excluded because they may continue to grow. A failed or interrupted start may leave a partially restored session. Preserve the directory and inspect the error before taking further action.

The recovery sends no quota request. Count it separately from D3. Confirm a fresh loaded baseline and the scope of any subsequent control before evaluating persistence across a planned restart.

### Recheck the recovered UE

Keep the terminal showing R1 UE DELIVERY CONFIRMED open. In a separate shell at the repository root, run the ping check. The script matches the gNB PID and log inode to a single recovery directory, verifies both local manifests and prints the recovery manifest digest for comparison. The manifests check internal consistency. Keep the raw files private.

~~~bash
bash experiments/check_r1_loaded.sh --ping
~~~

Only after RECHECK PASSED, with the single-UE lab idle, use the same free terminal for the optional baseline. Stop on any error or release.

~~~bash
bash experiments/check_r1_loaded.sh --load
~~~

This repeats the delivery check, then offers 35 Mbit/s of reverse UDP for eight seconds on the lab tunnel, using 1,200-byte payloads and port 5209. The two consecutive 100 ms bins begin 4 s after the first captured matching source packet. Each must have at least 50 populated target slots, a peak of 47–49 PRBs, source payload of at least 30 Mbit/s and positive UE payload. The two captures must agree on the flow and report zero kernel drops. The check uses the original WP2 readers and stores a fresh private directory for each invocation. A match establishes consistency with the loaded reference in those bins only. It cannot identify a configured quota or establish persistence across a restart. Neither mode issues E2 commands or restarts the radio.

### D3 context and baseline audit

From the repository root on the December lab host, use the free terminal. This reads local archives and the beginning of each gNB log. It sends no traffic and requires no service changes.

~~~bash
bash experiments/audit_r1_d3.sh
~~~

The audit checks the digests from the [loaded reference](../evidence/r1_loaded_20261219.json), decodes both UDP captures and reproduces the two bins with the archived readers. It compares the two E2 setup pairs, their direction-specific tags and the order of setup and baseline. It looks for the expected numerical mapping and grant lines in the first 16 MiB of each gNB log. These log samples are supplementary observations at audit time. Missing or rotated logs leave that comparison incomplete. Reused identifiers and matching SCTP endpoints cannot prove continuity of the original UE context.

The [seven source hashes](../experiments/r1_d3_source.json) identify files from OCUDU revision [050a2bb](https://gitlab.com/ocudu/ocudu/-/tree/050a2bb72e1d794cd60570d809987c1fcda3e54b). They compare checkout contents only. Binary provenance requires a separate build record. The Action 6 executor translates the CU F1AP identifier. The DU configuration procedure resolves the UE and derives grant limits. The scheduler stores these in UE cell configuration and intersects them with cell constraints. Creation and deletion operate on UE contexts. A 48-PRB peak is an observed reference, not a direct reading of the configured ratio.

#### D3 pilot observations

For one isolated single-UE pilot, retain the 35 Mbit/s offered load and the two-bin demand, coverage and delivery checks above. Collect a new baseline immediately before the trial. Match one 20% request to its ACK or failure and require a peak of 10 ± 1 PRBs in each of the two bins starting 50 ms after ACK and again in the last two full bins before the planned stop. Collect continuous E2 evidence covering the interruption and any intervening writes. Record both process epochs, UE context events and any explicit policy reapplication. Mark the interruption UNKNOWN.

After reattachment, observe two 100 ms bins beginning 4 s after the first matching source packet of a new eight-second flow, before issuing another control. Report the observed band, any competing control and whether the original policy still applies. Without evidence of continuing scope, report the post-attachment observation separately and leave persistence unresolved. Record a separate 100% restoration and its measured effect when the target is confirmed. Keep missing measurements and failed attempts. This audit never starts that pilot.

### D3 source timing audit

Keep the replacement UE terminal open. Use the free terminal to run the following from the repository root. This reads the archived pilot and earlier setup capture. It starts no traffic, sends no controls and requires no elevated privileges.

~~~bash
bash experiments/audit_r1_d3_timing.sh
~~~

The [pilot summary](../evidence/r1_d3_pilot_20261219.json) comes from the operator transcript and screenshot. The initial flow was scheduled for 30 s. The stop marker came 34.238 s after the baseline marker, which precedes capture and traffic startup. Process liveness cannot confirm offered demand. The audit reports the first and last matching packet times, the nominal end estimated from the first source packet, and the final two packet counts on each interface. A negative last-packet offset means the packet preceded the stop request. A gap in the capture alone cannot identify a cause.

The wrapper checks the private manifest before and after replay. It writes a separate timing report, checks control joins and compares all six decoded UDP streams and five fixed windows with the archives. Keep the original two 100 ms bins ending at the stop request even if earlier bins would qualify. Neither this replay nor a longer traffic flow resolves the original policy's scope after reattachment. Before a future trial, establish that scope, rebind the new session, budget for decoding delays and verify current source demand before interrupting service. Preserve inconclusive trials.

### D3 source coverage before restart

Use `bash experiments/review_r1_d3_guard.sh "$pilot" "$message"` from a clean checkout. Pass the original D3 pilot folder first and the replicated D4 message folder second. The D4 manifest check is for evidence continuity only. The two experiments have separate inputs. The wrapper verifies the D3 manifest before and after the replay. It reads saved TSV files and the DU log with the public readers after checking that they match the archived versions. It writes a new sibling directory and requires no privileges, running UE or network traffic.

Keep the original three pre-restart windows fixed. For a diagnostic ending at time T, evaluate source counts in [T−250,T−150) and [T−150,T−50) ms. Each 1,200-byte datagram contributes 0.096 Mbit/s in a 100 ms bin, so the existing threshold of 30 Mbit/s requires at least 313 datagrams per bin. The timing check uses no packets at or after the cutoff. The final observation still uses [T−200,T−100) and [T−100,T). Retain the original demand, source-span, delivery, slot and peak checks. A provisional pass cannot substitute for the final observation.

For the exploratory sweep, step back from the true stop in 100 ms increments and include each pair whose final observation starts at least 50 ms after the cap ACK. These overlapping pairs share packets. The diagnostic and final windows overlap for 150 ms, so their agreement is descriptive. The report counts cases where both final source bins were empty yet the DU slots, low peaks and UE delivery alone would look adequate. It also counts preliminary passes followed by UNKNOWN. Never move the actual stop marker to an earlier qualifying interval.

The [archived replay](../evidence/r1_d3_guard_laptop_20261221.json) returned BLOCK for the actual stop. Among 170 overlapping windows, 135 passed provisionally and one of those ended UNKNOWN. All 34 windows with zero source packets in both final bins still showed low peaks, sufficient slots and UE delivery. Keep the original UNKNOWN and the unresolved policy scope across UE contexts.

### D3 session review

The [recorded preflight](../evidence/r1_d3_preflight_20261221.json) stopped in the session guard. This check searches the whole original UE console for a release. It runs before the five-ping delivery test. A later successful attachment could coexist with an earlier release in that file.

On the original ZeroMQ bench leave the radio terminal open. Use the free terminal for `bash experiments/check_r1_d3_session.sh --probe`. The wrapper checks the stopped rehearsal manifest and all four files, verifies the pilot archive and records the result in a new private directory. It requires the original host boot, replacement PIDs and process start times, gNB log inode, pinned executables and configurations, and the Open5GS and UE routes. It uses sudo for process and namespace checks and at most five ICMP requests through the lab UE. There is no iperf load, quota request, process shutdown or service restart.

| Outcome | Interpretation |
|---|---|
| SESSION_CHANGED | The recorded session could not be matched throughout the review. Inspect the binding before further work. |
| RELEASE_WITHOUT_DELIVERY | Both logs support release. There were zero replies, zero fresh matching grants and no gNB log growth during the probe. No cause is inferred. |
| DELIVERY_OBSERVED_REVIEW_BINDING | Five replies and fresh grants corroborate current delivery. A past release still prevents reuse of the original binding. |
| CONTEXT_CHANGED or INCONCLUSIVE | Keep the report and review changed, incomplete or conflicting evidence. |

No outcome authorises reuse of the original session for a new trial. Keep the original console and all archives intact. A newly established session needs independent checks of its association, mapping, load baseline and policy scope.

### D3 recovery of the released lab pair

The [corrected probe](../evidence/r1_d3_session_20261221.json) at revision `661116e` recorded RELEASE_WITHOUT_DELIVERY. Both routes were present. The evidence does not identify the cause of release.

On the dedicated single-UE ZeroMQ bench only, keep the existing UE terminal open and leave other writers and traffic generators idle. In the free terminal, from the repository root as the lab user, run once.

~~~bash
bash experiments/recover_r1_d3.sh --recover-released-pair
~~~

This step uses sudo. It checks the private pilot, stopped rehearsal and diagnostic files against their manifests. It verifies the boot, services, binaries, configurations, process identities and gNB log. It repeats the five tunnel pings. Changed evidence or renewed delivery blocks shutdown. Only a matching release permits SIGINT to the recorded srsUE followed by the gNB. Each has a 30 s timeout. There is no forced kill or automatic retry. The old terminal may return to its prompt.

The wrapper preserves the previous gNB log, waits 65 s for the old association and captures E2 setup for 25 s while starting the gNB. It checks the peer, setup order and RC function 3 acceptance before starting the replacement UE. Confirmation requires a new process pair, matching UE context, live associations, five replies and fresh grants.

Keep the new terminal open after `D3 RECOVERY CONFIRMED`. Retain the private `r1-d3-recovery-*` directory and `recovery.sha256`. The manifest includes a snapshot of the UE console. The growing console logs and preserved gNB log stay separate. If recovery stops, keep the output and any `partial.sha256` for review. Earlier shutdown or startup steps may already have taken effect. Inspect the remaining state before any further action.

Recovery sends no quota request and starts no throughput load. A new attachment cannot establish the policy scope of the previous one. Preserve the stopped rehearsal and use a fresh session binding for any future load check.

### D3 virtual marker rehearsal

**Historical procedure.** The [recovered rehearsal](../evidence/r1_d3_rehearsal_20261221.json) is complete. Use the [archive audit](#d3-rehearsal-audit-and-ue-scope) below for review. Do not repeat the load to reproduce a timing sample.

The [first attempt](../evidence/r1_d3_preflight_20261221.json) stopped before load. The [recovery](../evidence/r1_d3_recovery_20261221.json) at `c845f2e` subsequently established a new attachment. The old command is retired. Leave the replacement UE running in its own terminal. Use the free terminal on the same dedicated single-UE ZeroMQ bench as the lab user. Keep other traffic generators and control writers idle. Run once from the repository root.

~~~bash
bash experiments/run_r1_d3_rehearsal.sh --recovered-load-only
~~~

The wrapper checks the original pilot and guard archives. It uses sudo for process identity checks, namespace access, tunnel pings and bounded traffic and captures. Before load it verifies the recovery manifest and all 12 listed files, including the release recheck, setup capture, replacement process record, console snapshot and delivery report. It checks the current boot, services, radio identities, configured files, log inode, UE mapping and associations against the recovered session. A fresh probe must return five replies with matching grants. Changed identity, release or incomplete delivery stops the run before load. Save the output and inspect the session separately if it stops. The script starts no quota writer and restarts no services. It does not monitor E2 for other writers.

A fresh private directory keeps this attempt separate. After binding, `binding.json` records the recovery commit, manifest digest, setup digest and frame numbers. The timing and scoring rules below are unchanged. Preserve the evidence directory and `rehearsal.sha256` even for an inconclusive result.

Use one reverse UDP flow at 35 Mbit/s with 1,200-byte payloads for 45 s on port 5210. Captures run for 60 s. T is exactly 35 s after the first matching source packet timestamp. The source reader polls the flushed capture file, consumes complete records only and waits for the first observed packet timestamp at or beyond T−50 ms. This later packet indicates availability and is excluded from the counts. The previous two 100 ms bins must each contain at least 313 datagrams. The observer must compute those counts before T. The report separates the offset from cutoff to observation, the time to compute the counts and the remaining margin to T. This measures one local file reader. It excludes logging the decision, dispatch and radio response.

Require clean capture and traffic exits, no kernel capture drops and agreement of early counts with the closed capture. The baseline at [4,000,4,200) ms after the first source packet and final [T−200,T) each require two bins with at least 50 populated slots, 47–49 peak PRBs, positive UE delivery and at least 30 Mbit/s at the source. Require UE capture coverage across both windows. To test the planned five-second reserve, require the source span to reach T+5 s and at least 313 datagrams in each of those 50 consecutive 100 ms bins. This extra check applies only to the rehearsal. No earlier or later window may replace a failed one.

Record REHEARSAL_MATCH only when all checks pass. Otherwise retain INCONCLUSIVE or the preflight/collection error with the private manifest. Keep raw captures, logs and timestamps local. Even a match gives no evidence about cap persistence or the applicability of a policy after a restart.

### D3 rehearsal audit and UE scope

On the original laptop run `bash experiments/audit_r1_d3_rehearsal.sh`. This reads archived files only. It writes a new private report and `audit.sha256`. The two early bins span [−250,−50) ms relative to the marker. The two final bins span [−200,0) ms. Their intersection is 150 ms. Count [−250,0) in five separate 50 ms bins. The last bin was outside the provisional decision. Retain it regardless of demand. The reported minimum in the next 50 consecutive 100 ms bins is 361 packets, or 34.656 Mbit/s of payload. A 313-packet threshold corresponds to the first whole packet count reaching 30 Mbit/s.

The [12 source hashes](../experiments/r1_d3_lifetime.json) identify the following static trace at [OCUDU revision 050a2bb](https://gitlab.com/ocudu/ocudu/-/tree/050a2bb72e1d794cd60570d809987c1fcda3e54b). File names refer to the unique paths in the hash record. Line numbers are inclusive.

| Question | File and lines | Observation |
|---|---|---|
| Which object receives the request? | `e2sm_rc_control_action_du_executor.cpp` 225–231 and `du_ue_ric_configuration_procedure.cpp` 37–53, 77–102 | The executor translates the CU identifier. The DU resolves a UE and sets grant limits in its scheduler request. |
| Where does the limit apply? | `ue_configuration.cpp` 692–695, 868–872, `ue_configuration.h` 122, 234 and `grant_params_selector.cpp` 216–220 | The scheduler updates the UE cell's allocation configuration when supplied. The grant selector intersects the PDSCH interval with other limits. |
| What does creation request? | `ue_creation_procedure.cpp` 225–229, `scheduler_configuration_helpers.cpp` 65–106, `ocudu_scheduler_adapter.cpp` 14–22 | The helper constructs a scheduler request without setting the optional resource allocation field. The adapter passes the request configuration onward. |
| Is a prior cap copied in this path? | `sched_config_manager.cpp` 183–190, `du_cell_group_config_pool.cpp` 132–147, `ue_configuration.cpp` 799–806, 849–853, 868–872 and `scheduler_configurator.h` 56–61, 80–86 | Creation constructs a new configuration from the creation request. The default PDSCH interval runs from zero to MAX_NOF_PRBS. That bound does not predict a particular observed peak. |
| What happens on normal deletion? | `ue_deletion_procedure.cpp` 42–54 and `sched_config_manager.cpp` 291–299 | The deletion path removes the UE and clears the scheduler entry. A process restart need not execute this path. |

The reviewed path supplies no evidence of automatic transfer of a previous per-UE cap. Other components could reapply policy. Static inspection cannot prove that any particular path ran or settle a policy contract. Record a new attachment as a separate observation unless there is an explicit cross-attachment obligation, a verified identity mapping and evidence of the controls in between. Reused identifiers and a 48-PRB peak alone cannot establish divergence. The original pre-stop bins still lack source demand.

The [laptop audit](../evidence/r1_d3_archive_20261221.json) reproduced both captures against their exports and all 12 source digests. The five counts were 183, 182, 182, 183 and 182. The last 50 ms contained 182 packets. These measurements resolve the final interval in the rehearsal only. Defer another persistence trial until an applicable policy contract and a verifiable cross-attachment identity mapping are available. A repeat without those inputs could measure grant behaviour across a restart but would leave the central attribution question open.

### Archived control frame comparison

Run `bash experiments/review_r1_control_frames.sh` from the original laptop checkout. This checks the D3 audit manifest and its three entries. It then reads the two sealed WP2 captures and the original D3 pilot, using the published setup and control joins. It needs TShark and the local archives. It requires no sudo, running network services or new traffic. Keep the output under the separate private directory with `frames.sha256`.

The comparison is retrospective. Include every WP2 request (50 per run, including the UNKNOWN) and both D3 requests in their original groups. The D3 requestor ID repeats across the two associations. Reuse the setup-specific joins, with the cap before the interruption and restoration after it. Preserve the original verdicts. Match frame numbers and host timestamps against the classic pcap records. Stop for missing or reused frames, truncation or inconsistent joins.

For each request frame compare the SHA-256 of each contiguous eight-octet window with the archived synthetic header digest. Compare every contiguous 79-octet window with all 101 fixed message digests. Repeat on its ACK as a negative control. Report BOTH_MATCH only for one header followed by one non-overlapping message matching the scheduled effective maximum and no ACK hit. Report a reference in the ACK, ambiguous hits, absent message, unresolved header or order, and other reference separately. Retain all rows. A matching span is evidence of byte occurrence in one frame. It does not locate an ASN.1 field by decoding, attribute authority or establish application. The check does not reassemble fragments across frames. A missing match is inconclusive.

The scheduled inputs are in range. The helper maps both 100 and 101 to 100 in the separate synthetic test. A byte match for 100 cannot identify the original proposal by itself. This comparison introduces no out-of-range lab trial. Live D4 stays open.

The [laptop comparison](../evidence/r1_control_frames_20261221.json) found both spans in 50/50, 50/50 and 2/2 requests respectively. None of the 102 paired ACK frames contained either reference. Run 1 attempt 34 remains UNKNOWN for the effect review.

### Archived control fields

Use the original laptop and a Python environment with `experiments/d4-decode-requirements.txt` installed. Set `D4_PYTHON` to its Python executable and run `bash experiments/review_r1_control_fields.sh`. The wrapper runs the [public decoder examples](../REPRODUCE.md#archived-control-fields) and reads the earlier five files, captures, schedules and local pinned xApp sources. It writes a new private directory. No running UE, elevated access, radio operation or packet transmission is required.

First verify the earlier frame manifest, all five entries and the reconstructed report. Reuse the same TShark joins and all 102 pairs. Extract one complete SCTP DATA payload per selected frame using the link, IP and chunk lengths, independently of the earlier byte search. Stop on fragmentation, multiple DATA chunks or unsupported layouts. Decode the E2AP request and ACK with pycrate 0.8.1, require no trailing bits and check procedure 4, function 3, requestor and instance IDs. Check the pilot requestor within each original association. Require unique IE IDs and extract the request header and message from IEs 22 and 23. Neither field may be present in the ACK.

Check both field digests, decode the v5.00 service model with asn1tools 0.167.0 and require identical re-encodings of the two service model values. Check the Format 1 header, Style 2, Action 6, F1AP ID 0 and parameters 11, 12 and 13 against zero, the scheduled maximum and zero. Retain the three groups. Require equality with the previous screen and all 102 pairs for a complete report. Stop and inspect any unresolved case privately. A decoder or layout mismatch alone cannot establish a failed control. A match cannot establish authority, initial proposal, policy continuity or radio effect.

On 21 December the [laptop report](../evidence/r1_control_fields_20261221.json) matched the scheduled triplets and request and ACK identifiers for 50, 50 and 2 pairs. The first two groups cover the two WP2 holdouts. The pilot uses two different attachments. Keep those two requests separate from holdout effect statistics.

### Paired WP2 effect replay

Run `bash experiments/review_r1_paired_effects.sh` on the original laptop. No new installation, packet capture, Docker access, privilege or radio session is needed. Verify the original field manifest and four files, then the two WP2 manifests and frozen reviewer hashes. Recompute all 100 score rows from the archived inputs using the original scorer in a temporary directory. Require exact agreement with the archived rows. Join each decoded triplet by run, schedule position and target. Preserve all 50 positions, including attempt 34. The D3 pilot is outside this comparison.

For each quota report the number of pairs, pairs verified in both runs, pairs with the same ordered peak vector, and pairs with all four peaks exactly at the reference. Include sparse bins in peak comparisons. Verification still requires the original demand, delivery, slot coverage, timing and peak conditions. Equality of observed peaks alone never overrides UNKNOWN. These are descriptive counts on one schedule.

The wrapper writes `paired.sha256` and a derived count table in a fresh evidence directory. It prints the [column definitions and counts](../REPRODUCE.md#paired-wp2-effect-replay) without host or device identifiers, addresses, timestamps, frame numbers or payloads. Keep raw data on the laptop.

### Verifying the original paired export

The [22 December summary](../evidence/wp2_paired_20261222.json) records the output of the original replay at `d89ffcf`. Use the [archive check](../REPRODUCE.md#reviewing-the-22-december-paired-results) on the public table, then compare with that directory using `--archive`. It checks the five original file hashes, the CSV schema, all 50 positions and their post-ACK outcomes. Preserve the original directory. If the check fails, retain the reported aggregates separately and investigate the discrepancy before using the affected copy. No radio session or elevated privileges are needed.

### Archived writer values

Run `bash experiments/review_r1_writer_values.sh` once on the original laptop. It reads only archived inputs and writes a new evidence directory. It requires no live session, new capture, elevated privileges or additional packages.

1. Verify the January manifest and each file, then verify the earlier field report against its receipt. Retain all 50 + 50 + 2 decoded records.
2. In each WP2 run, check the frozen writer and collector, schedule, capture manifest, writer log and frozen results through their checksum links. Match the numbered lines by run and attempt. Require the scheduled quota and a joined ACK at each position.
3. For the D3 pilot, verify the two writer logs and events against the original pilot manifest. Join cap and restoration separately to their recorded invocation spans and transactions. Preserve the original inconclusive D3 verdict.
4. Compare each logged maximum as written with the decoded maximum. Report every differing position. For the 21 scheduled 100% controls also count the logged 100 and 101 values. These are selected by schedule before reading the logs. Missing, ambiguous, malformed or duplicate markers stop the comparison.
5. Report the signed minimum and maximum of request timestamp minus writer timestamp, in nanoseconds per group. A writer timestamp later than its request, at or before the previous ACK, or outside its D3 invocation span requires review. Equality with the request is allowed at the recorded resolution. The printed timestamp precedes the helper call in the source. These wall-clock differences include logging and timestamp placement uncertainty. They cannot isolate encoder or network latency.

Keep raw logs private. The summary includes counts, exception positions and relative timing only. Review any flag before interpreting it. Even a consistent writer line cannot establish an earlier proposal, approval or independent application. No outcome here closes G2.

### D5 observation start

The [original replay](../evidence/r1_d5_guard_20261222.json) is complete. To inspect that export, use the [read-only comparison](../REPRODUCE.md#d5-observation-start). The following steps describe how to regenerate it.

Run `bash experiments/review_r1_d5_guard.sh` on the original laptop. This offline diagnostic tests whether the 50 ms wait affects the recorded classifications. It uses both completed WP2 holdouts, including the first change from 100% to 20% in each. It requires no running UE, sudo, new traffic or radio command.

1. Check the original writer receipt and its four entries. Replay the frozen scorer against each verified archive and match the published paired table. Exclude the separate D3 pilot from timing analysis.
2. From each ACK, divide the next 250 ms into five consecutive 50 ms slices, including the left edge and excluding the right. Keep occupied new downlink slots, peak PRBs and source and UE datagram counts. The new `bins.csv` contains run number, attempt, previous and requested maxima and those 20 derived integers per command. It omits absolute times and identifiers.
3. Compare [0,100) and [100,200) ms against the frozen [50,150) and [150,250) ms. Add adjacent counts and take the larger peak. Require agreement with direct 100 ms measurements for both starts and with all 200 published bins for the frozen start. Keep positive UE delivery, at least 30 Mbit/s source demand, at least 50 occupied slots in each bin and the one-PRB tolerance. Both bins must qualify. Report missing coverage separately.
4. Print changes in reason by position. For each of 23 decreases per run, flag any first-slice peak more than one PRB above the new reference as a descriptive observation only. A single high peak cannot distinguish a transient from timing uncertainty. For a cap below 100%, two qualified bins both above the band yield a candidate for review. No candidate automatically establishes divergence.
5. Re-read the table separately and compare the summaries. Preserve the original frozen results. These windows overlap by 150 ms and share the same commands. This comparison adds no trials, measures no online decision time and cannot close G2.

### Observation timing and the next reservation

Run `bash experiments/review_wp3_guard_decisions.sh` in the original laptop checkout. This offline check requires the existing D5 and WP3 exports and Python with cryptography. It reads the two archives and writes a fresh private directory. No service, radio session, new packet capture or elevated privileges are needed.

1. Compare the five D5 files and four WP3 read-back files with their pinned manifests. Keep both schedules separate. Pair previous commands 1 to 49 with commands 2 to 50 in each run.
2. Score the previous action at both D5 starts. Keep the refresh window fixed at 250 to 50 ms before the next request. The earlier 50 ms wait and the later 50 ms processing allowance refer to different events.
3. Use the same synthetic approval per pair in separate ledgers. Only an initially VERIFIED state may adopt the later observation without explicit recovery. The 200 ms lease has 150 ms remaining at the logical reservation tick. The reported per-run minimum gap is used solely to check interval separation.
4. Recompute each private refresh label from its two bins and check the run, order, quotas, prior frozen verdict, refresh reason and originally recorded decision. Verify the new report against the [public reference](../evidence/wp3_guard_decisions_20261222.json). Retain the private CSV locally.

The [22 December laptop run](../evidence/wp3_guard_decisions_laptop_20261222.json) matched all nine input files and all 98 refresh rows. To check that exact output again, run `python3 -IB experiments/wp3_guard_review.py --archive "$original_output"` with `original_output` set to the directory containing its `decisions.sha256`. This reads the saved four files. A fresh run has its own timestamp and test duration, so compare its decision report separately.

An ordinary reservation for a proposed restoration is distinct from explicit trusted recovery. The replay holds each recorded pair fixed, even if a different decision could have changed later radio observations. It cannot establish live blocking, G2 divergence or online timing.

### D3 delivery and context

The [timing audit](../evidence/r1_d3_timing_20261219.json) reproduced both final bins with zero source packets. As a follow-up, use the free terminal on the original laptop. The comparison uses the pilot and timing archives only. It requires no live session and sends no traffic.

~~~bash
bash experiments/review_r1_d3_delivery.sh
~~~

The comparison verifies the two private manifests, timestamps, flow and record counts. For each of the 123 UE datagrams in the original two bins, it matches IPv4 addresses, UDP ports and the first 32 captured payload bytes against the entire pre-restart source flow. Each match requires exactly one occurrence at each interface and a source timestamp no later than the UE timestamp. Report absent, ambiguous and reversed-time observations separately. Summarise the capture-time differences only for unique matches. Retain only counts and timing summaries in the report. Truncated prefixes cannot prove full packet identity or isolate radio, buffering or scheduler delay.

Compare the two recorded PID and process-start tuples for each role and the E2 setup endpoints and tags. A new process or a reused numeric UE identifier cannot settle whether a prior policy applies. The 48-PRB observation preceded the explicit restoration. Neither the replay nor a matched datagram changes the original verdict.

For a future trial, define the policy lifetime and testable target first. Measure demand directly while the flow is running. Allow enough source and capture time for decoding and controller overhead. If the remaining time or recent source rate is inadequate, skip the interruption, restore the bound target under the existing safety checks and retain the incomplete attempt. Keep the same final two bins for analysis. A trial in a new context is a separate observation.

The [completed comparison](../evidence/r1_d3_delivery_20261219.json) found 123 unique earlier source-prefix matches and changed radio processes and E2 transport. Keep this as one inconclusive pilot. The original demand check failed and the UE policy lifetime remains unresolved.

### D2 single-writer comparison

The first D2 step asks how often a scheduled change by one writer would exceed the previous cap if an observer ignored the newer request. This is an exploratory comparison on existing data. It contributes zero new trials. Run from the repository root on the lab laptop.

~~~bash
bash experiments/review_r1_d2_control.sh --local-services
~~~

Omit the option for archive-only replay. The optional local Docker query lists just Compose service labels and states in the ric-m2 project, including stopped services. It reads no credentials, executes nothing in containers and changes no service. Its output stays in the private evidence directory. A runner may host multiple applications. An absent label cannot exclude another writer, and a second service does not confer permission to dispatch.

The wrapper compares the previous D3 report with the private manifest, checks both WP2 freezes and their direct-writer collectors, and replays the original reviewer in temporary directories. Keep all 49 adjacent pairs per run and never join runs across a restart. Verify that the first command qualified, that the earlier band still matched in the two 100 ms bins immediately before the next request, and that the new band matched in the two bins starting 50 ms after the next ACK. The immediate pre-request window is a retrospective check with zero decision lead. Use at least 50 populated slots, 30 Mbit/s at source, positive UE delivery and tolerance of one PRB in every measured bin. Retain UNKNOWN pairs with reasons.

For qualified pairs, compare the very same two later peaks with the previous reference. Count both above its upper bound only for a previous cap below 100%. Count both below its lower bound separately. Report by direction and keep adjacent pairs dependent. A later authorised increase can cause a stale comparison to flag an overshoot. This exercise does not measure an external intervention, a detector error rate or a failure of the original request. The two first scheduled transitions, 20% to 35%, provide matched examples across the two archives.

For a subsequent live D2 comparison, document the approved writers, their independently attributable releases and their association with the E2 transactions. Keep the UE session, offered traffic and observation rules fixed. Compare the same ordered settings with writer A alone and with the second change by writer B. Preserve evidence before and after each change, check for intervening commands and verify the final restoration separately. Treat replacement of a confirmed effect by an authorised later command as supersession. Keep ambiguity, insufficient observations and loss of context separate. A repeated process under the same runner identity cannot by itself satisfy the attribution requirement.

### D2 paired audit and synthetic attribution

Run from the repository root on the laptop that holds the original D2 and WP3 archives.

~~~bash
bash experiments/review_r1_d2_attribution.sh
~~~

The wrapper verifies both pinned manifests and all listed files. It reads the saved service snapshot without querying Docker. The only new files go into a fresh private evidence directory. No privileges, network traffic or lab processes are required.

Join each run by the two adjacent command numbers and check the quotas against the frozen schedule. D2 asks whether the earlier effect held immediately before the next request and whether the new effect subsequently qualified. WP3 asks whether to reserve using the earlier verdict and a refresh ending 50 ms before the request. Never feed the later outcome into that decision. The [two laptop executions](../evidence/r1_d2_attribution_laptop_20261220.json) reproduced the following counts on the same 98 pairs.

| Retrospective D2 comparison | WP3 reserved | WP3 blocked |
|---|---:|---:|
| Qualified | 95 | 1 |
| UNKNOWN | 1 | 1 |

The second part uses [synthetic records](../evidence/r1_d2_attribution_fixture_20261219.json) for one fixed two-command trace. Operator approval and writer release each cover the writer, session, target, request and quota. A separate observer signs the association with the ACK and observed peak. The two complete histories assign the second change to A and B respectively. The fixture requires distinct registered keys, uses ephemeral Ed25519 keys and publishes no secrets. Missing, mismatched or ambiguous evidence leaves attribution unresolved. This illustrates what an observer would need to attest. It does not test real identity enrolment, key custody, observer independence, freshness or the live dispatch path.

### D4 local quota validation

From the repository root on the lab laptop, run the following offline check.

~~~bash
bash experiments/review_r1_d4_local.sh
~~~

The wrapper verifies both original D2 manifests, checks their contents against reconstructed output digests and compares the reports and summaries byte for byte. It leaves the archives unchanged. A mismatch stops the wrapper before D4. To run just the development tests without private data, use `python3 -IB experiments/test_r1_d4_local.py -v`.

The [reference report](../evidence/r1_d4_local_20261220.json) covers one fixed synthetic HUMAN policy. Each case starts with a separate SQLite database, a signed chain and matching approval. Use the original WP3 issuance and reservation functions. The fixed expected outcomes cover all 101 whole percentages from 0 through 100, two immediately outside that interval, two around the schema's integer limit and eight non-integer inputs. Validate the exact ledger and both target rows after reopening each database.

| Input group | Local result |
|---|---|
| 20, 35, 50, 75 and 100 | Five reservations. Each produced one ledger row and set the selected target to PENDING. |
| The other 96 whole percentages, 101 and 2^53 − 1 | 98 policy rejections at issuance. |
| −1, 2^53, two booleans, null, a string, two floats, a list and an object | 10 schema rejections at issuance. |

The distinction between −1 and 101 follows from the monitor's nonnegative integer schema and its five-value policy. These are application-level decisions. A local rejection produces no E2 transaction, so no response is expected. For any separately approved live evaluation, distinguish local rejection, E2 failure, missing response after dispatch and ACK. Measure the resulting radio state independently. This wrapper never imports a radio writer, queries Docker or changes any service.

### D4 approval and encoding

Run the [offline trace](../REPRODUCE.md#d4-approval-and-encoding) without a radio session. With the five pinned sources already on the lab laptop, use a temporary environment that can see the system cryptography package. Package installation may use the network. The comparison itself requires no network or elevated privileges.

~~~bash
(
  set -euo pipefail
  umask 077
  lab="$HOME/Downloads/ric-graded-assurance"
  work=$(mktemp -d)
  python3 -m venv --system-site-packages "$work/venv"
  export D4_PYTHON="$work/venv/bin/python"
  "$D4_PYTHON" -m pip install --ignore-installed -r experiments/d4-requirements.txt
  bash experiments/review_r1_d4_trace.sh "$lab/platform/oran-sc-ric/xApps/python/lib" "$lab/evidence"
)
~~~

The [22 December laptop run](../evidence/r1_d4_trace_laptop_20261222.json) matched the public report with the pinned codec. To verify the receipt without installing dependencies, run `python3 -IB experiments/r1_d4_trace_receipt.py`. To compare the saved files, pass `--archive` followed by the original output directory from that run.

For a new replication, retain the new directory and `trace.sha256`. The wrapper compares `trace.json` byte for byte. A mismatch stops the run. The local monitor checks the original maximum before the adapter compares its input and output. Rejection at any of these stages leaves the reopened ledger empty. The fixed header does not establish a live mapping to the synthetic target.

### D4 before message packing

The [laptop replication](../evidence/r1_d4_local_laptop_20261220.json) matched the 113 local cases and compared both D2 output pairs byte for byte. The [laptop helper replay](../evidence/r1_d4_prepack_laptop_20261220.json) matched the development report on the overlapping integer inputs. Reviewers can use the [public helper replay](../REPRODUCE.md#optional-d4-helper-replay) without either private archive.

The following wrapper is for the original lab checkout only.

~~~bash
bash experiments/review_r1_d4_prepack.sh
~~~

The wrapper reads the D4 laptop archive, checks its pinned manifest and compares the report with the reference. It verifies the local [OSC helper](https://github.com/srsran/oran-sc-ric/blob/621ade26251f69a4ad079ba98bb708d8e5aeeb98/xApps/python/lib/e2sm_rc_module.py#L121-L183) and [DU source](https://gitlab.com/ocudu/ocudu/-/blob/050a2bb72e1d794cd60570d809987c1fcda3e54b/lib/du/du_high/du_manager/procedures/du_ue_ric_configuration_procedure.cpp#L73-109) by digest. A mismatch stops the comparison. Retain the discrepancy for review. The DU file provides source provenance only. The test cannot attest to the running binary or installed container.

The test isolates the Python helper through construction of its message dictionary. It replaces PLMN conversion and header packing with local stubs, preserves the ratio guard and returns the dictionary before message packing. The xApp module is never imported. There is no transport, live writer or radio operation. Parameters 11, 12 and 13 are read by identifier. The [development report](../evidence/r1_d4_prepack_20261220.json) covers 103 integer maxima from −1 to 101 with minimum and dedicated ratios set to zero. The remaining ten WP3 cases test types or the integer representation limit and are outside this sweep.

| Original maximum | Local WP3 result | Separate helper dictionary |
|---|---|---|
| −1 | Schema rejection | 0 |
| 0 through 100 | 5 reserved, 96 policy rejections | All 101 unchanged |
| 101 | Policy rejection | 100 |

Two additional checks held the minimum at 20. A maximum of 19 returned before dictionary construction and 20 produced the expected equal bounds. These are controls outside the 103-case count. Passing a value into a dictionary establishes neither successful encoding nor acceptance at the DU.

### D4 offline ASN.1 round trip

Use the [public procedure](../REPRODUCE.md#optional-d4-codec-replay) with the pinned upstream files, or pass the lab checkout’s existing `xApps/python/lib` directory and an existing output parent to `bash experiments/review_r1_d4_codec.sh`. Set `D4_PYTHON` to the Python interpreter with the three pinned dependencies. This stage never starts the xApp, builds an E2AP request or opens a transport.

The script verifies five source digests and restores the helper’s original PLMN conversion and header packing. It stops the helper at the message dictionary, passes that dictionary to the original packer and decodes in a fresh compiler instance using the same ASN.1 library and schemas. It checks the full structure, ratios by identifier and byte equality after re-encoding. The 103 proposals use the same synthetic identifier, minimum and dedicated ratios. The two ordering controls remain separate. A mismatch stops the check. Preserve it with the package versions and checkout revision.

The [development report](../evidence/r1_d4_codec_20261220.json) contains a digest per encoded message. The two equal pairs follow from the helper mapping. The [laptop run](../evidence/r1_d4_codec_laptop_20261220.json) reproduced this report using the same codec. It repeats the input set.

### D4 second decoder

See the [public procedure](../REPRODUCE.md#second-asn1-decoder). Pycrate compiles the same schema text independently. Check both full consumption and structural agreement, including the fixed header, and retain the original maximum in every row. The [development result](../evidence/r1_d4_decode_20261220.json) covers asn1tools encoding followed by pycrate decoding only. The separate 20% re-encoding probe raised `IndexError`. Its outcome is recorded after all decode checks. Reproducing this exception confirms the report, while successful re-encoding would require a new comparison. Neither outcome establishes DU behaviour.

### D4 standalone OCUDU codec

The [second-host report](../evidence/r1_d4_decode_laptop_20261220.json) repeats the one-way result. Use the [OCUDU procedure](../REPRODUCE.md#standalone-ocudu-codec) to assess the reverse direction offline. Compare decoded parameter IDs 11, 12 and 13 separately from byte equality. Re-decode the OCUDU output with each Python implementation. Retain any error as an outcome separate from a decoded value mismatch. The [development results](../evidence/r1_d4_native_20261220.json) include the proposal, decoded maximum, output length, equality flag, asn1tools outcome and native digest per case. No E2AP request or DU process takes part.

### D4 quota field audit

The [laptop comparison](../evidence/r1_d4_native_laptop_20261221.json) reproduced the 103 native cases. Follow the [length procedure](../REPRODUCE.md#quota-integer-lengths) with the original locally built executable or a fresh trusted build. Keep the two zero maxima in the denominator and report the positive controls separately. Stop on an input digest mismatch, an incomplete decode or any difference outside the three fields. Archive the new report separately from the input build. No controller or radio service is required.

### D4 standalone integer reference

Use the [offline replay](../REPRODUCE.md#standalone-integer-reference) to compare the archived widths and test signed boundaries independently of the message schema. On the laptop, give the wrapper an existing output parent and the original field audit directory as its second argument. Check the four archived files against the reconstructed manifest. Preserve any mismatch for review. The optional encoder test covers isolated integers only. The full-message comparison and live D4 remain separate.

### D4 complete synthetic message

Follow the [fixed message check](../REPRODUCE.md#fixed-message-reference). The optional second argument to the wrapper verifies the four original integer files without executing archived code. The published result uses the same effective values and one configuration. A successful replay reproduces the recorded difference between implementations. Do not count it as an independent trial or an ACK.

For D4, distinguish the proposed value, the value approved by the gate, the value handed to the encoder, the decoded request and the independently observed effect. An observed maximum of 100 alone cannot identify the original input. A local rejection, pre-packing adjustment or missing transaction does not count as an acknowledged divergence. Keep live D4 open until those stages are independently evidenced.

### Single-UE D3 pilot

**Historical procedure only.** The December trial has run once. Do not rerun this command against the replacement session.

The [local scope audit](../evidence/r1_d3_scope_20261219.json) reproduced the reference and found repeated numeric identifiers across differing E2 associations. A new attachment can instantiate a new target. This pilot measures grant behaviour following a controlled interruption of the gNB and replacement of the UE process. It cannot isolate a gNB-only causal effect or establish a continuing configuration contract. The test uses the direct lab writer. It provides no evidence of live A3Gate mediation.

**Service interruption.** Use only the dedicated December lab when no other writer, traffic test or user relies on it. Keep both terminals open. Run once from the repository root in the free terminal. The explicit option permits one in-range 20% setting, a graceful restart of the pinned radio pair and a separate 100% restoration attempt. The original UE terminal should return to a prompt. The replacement runs in the invoking terminal. The core and RIC stay running.

~~~bash
bash experiments/run_r1_d3.sh --restart-lab-pair
~~~

The wrapper checks the audit and recovery manifests, current boot, container images, original binary and configuration hashes, target mapping, session, tunnel and live association. A 240 s E2 capture spans the intervention. UDP uses 1,200-byte payloads at 35 Mbit/s on the local tunnel. D3 uses temporary ports 5210–5212. The preliminary baseline and post-ACK checks use snapshots of complete packets. An ambiguous response, missing evidence or an unqualified initial band prevents the planned restart. The pilot records the host time immediately before requesting SIGINT on the gNB, then stops the original UE if still present. Two full 100 ms bins ending at that request timestamp are assessed retrospectively. This timestamp is a host-side marker, not a measurement of the final radio slot.

After 65 s of association cleanup, the pilot verifies the new E2 setup, RC function and attachment. An eight-second flow measures the post-attachment band before the separate restoration. A further flow measures the restore effect. Each printed row gives populated slots, peak PRBs, source Mbit/s and UE Mbit/s. LOW_BAND means both peaks lie in 9–11 PRBs. REFERENCE_BAND means both lie in 47–49 PRBs. OTHER_BAND denotes other qualified peaks. UNKNOWN denotes inadequate observation. These labels describe bins. Review the request and ACK, context lifetime, policy applicability, intervening traffic and restoration independently. Never promote a new-context observation to an acknowledged divergence on identifiers alone.

On an early fault the script can attempt one restore if a cap was attempted, the target remains bound and there is no known competing control. It never force-kills radio processes or repeats the restore. A failed transition can leave the pair stopped or the quota unconfirmed. Preserve the output and stop for review. Do not rerun automatically. Completed evidence is in the new private directory under pilot.sha256. The active console streams and the prior full gNB log are excluded. The script keeps the replacement UE running after END D3 PILOT.

**Venue.** Run [280] as a PST 2027 Security-track regular-paper project. The supervisor’s internal dates are **12 March 2027** for the full draft and **8 April 2027** for submission. The official deadline is **10 April 2027**. The regular-paper target is 10 IEEE two-column pages including references and appendices. The CFP requires double-blind review. The conference is 25–27 August in Sheffield. [Official PST CFP](https://pstnet.ca/pst2027/callforpapers.html)

**Current priority.** G1, the aligned benign R1 exhibit and both WP2 holdouts are recorded. For **8 January 2027**, review the three planned scenarios against the response and independent observations. Only a confirmed acknowledged divergence satisfies the outstanding G2 criterion. Keep rejections, missing evidence and synthetic examples separate.

## 1. WP1 / G1 execution order

1. **Inventory and pin the running stack.** In each actual checkout, record `git rev-parse HEAD` and `git status --short`. Record host/CPU, OS, container image IDs or digests, ZeroMQ and UE build, Open5GS build, OCUDU build, OSC RIC and xApp versions, lab target mapping where relevant, plus capture and observer tools. Retain full local configs and checksums. Use redacted configs and pseudonymous targets for any shared copy. Confirm UE attach, a user-plane flow through the UE and E2 Setup with the RC RAN function advertised before attempting a write. Preserve the decoded advertisement and the control identifiers actually used.
2. **Resolve the control mapping.** Read your pinned `simple_rc_xapp.py` and `e2sm_rc_module.py`, then trace the OCUDU RAN function registration, RC header/message decoder, Action 6 handler, configuration callback and DU scheduler consumer. Record source file and function at each step. The upstream encoder maps the quota helper to Style 2 / Action 6 and passes ratio-labelled values. The README contains both Action 2 and Action 6 descriptions and mixes count-style output with ratio wording. Separately establish the encoded unit, numerical range, treatment of min/max/dedicated values, percentage denominator and rounding if any, and the actual object changed by the DU. A UE ID in the header alone does not establish per-UE application. [Upstream README](https://github.com/srsran/oran-sc-ric) · [Encoder](https://github.com/srsran/oran-sc-ric/blob/main/xApps/python/lib/e2sm_rc_module.py) · [OCUDU source](https://gitlab.com/ocudu/ocudu)
3. **Establish a benign traffic baseline.** Place the iperf3 server in the UE-side network context and the UDP client on the DN side, then confirm the traffic uses the UE tunnel. Measure a stable baseline and set a fixed offered rate above the observed unconstrained downlink capacity. Log the receiver throughput, loss and interval duration, nominally 100 ms if supported by the deployed build. Save sender and receiver logs. For example, after substituting the lab values, the normal DN-to-UE client form is `iperf3 -c <ue-tunnel-ip> -u -b <offered-rate> -t <seconds> -i 0.1`. Record achieved demand at each step, with the same radio and traffic settings. [iperf3 documentation](https://software.es.net/iperf/invoking.html)
4. **Capture and make one valid change.** On the authorized isolated bench, have only the intended RC writer active. Start capture before the write and match the E2 Request and ACK or Failure using association, RIC Requestor/Instance IDs, RAN Function ID and call-process ID when available. Example capture command once the interface and lab endpoints are verified: `sudo tcpdump -i <e2-interface> -nn -s 0 -w e2.pcap 'sctp and host <ric-e2-ip> and host <gnb-e2-ip>'`. Keep the packet capture, the decoder/tool version, frame numbers and observation logs. Use the pinned xApp’s documented benign control interface. Do not assume the stock periodic example emits the required sequence. Once ratio semantics and valid companion fields are confirmed, collect the **100 → 20 → 50%** sequence and reproduce it. If this build uses different units, record the mapping and report the actual supported settings.
5. **Separate ACK, effect and VERIFIED.** Preserve request, ACK/Failure, first sustained matching effect, first qualified verification and terminal state as separate milestones. Record whether the effect comes from DU grant observations, UE grants, or UE throughput. Align timestamps on one host with a documented reference and boot ID. Normalize pcap wall time and process clocks before subtraction. Never subtract raw wall and monotonic time or compare monotonic timestamps across a restart. A signed negative ACK-to-effect offset is a valid observation if the uncertainty and ordering are established. If the effect falls in a sample interval, preserve the interval or the timestamp convention and its resolution. Preserve timeout and missing-effect rows.
6. **Complete G1.** Obtain the reproduced steps, a 30-command ACK-to-effect campaign and a pcap with a verified Request/ACK or Failure join. Fill `ACK_Semantics.md` from the evidence starter, including the deployed source’s ACK location relative to scheduler update and actual observation. Add the observer inventory and the C1–C3 / R0–R8 exhibit map below. Use a private repository for the capture or keep it in private storage and record the filename and hash in the private evidence record until a suitable Git destination exists. If blocked on 18 December, follow the supervisor’s srsRAN Project + OSC RIC fallback and decide by **8 January**. If neither implementation works by 8 January, use the emulated E2 fallback for protocol evaluation and remove the real E2 claim from the short-paper scope.

## 2. Execution gates

Dates are the supervisor’s schedule. Work packages overlap by design.

| Work package | Scheduled window | Steps and evidence to close it |
|---|---|---|
| WP1 E2 control and ACK semantics | 7–18 Dec 2026 | Follow §1. G1 requires reproduced steps and source-linked ACK evidence. R1 later adds the full variant table and divergence exhibit. |
| WP2 Observers and VERIFIED | 14 Dec–29 Jan | Confirm DU PDSCH grant fields, derive PRB per slot for the actual quota scope, measure logging overhead, check UE throughput/decoded grants, and collect KPM. Separate calibration and evaluation. **G2:** 50 consecutive benign commands VERIFIED and ≥1 real DIVERGED. If DU read-back is unavailable, use the supervisor’s UE-side plus KPM fallback and label the result effect-based, with independent UE support required. |
| WP3 Monitor and restricted adapter | 7 Dec–29 Jan | Implement the signed event schema, RFC 8785 canonicalisation, domain-separated SHA-256, per-principal Ed25519, eight graph predicates, short-lived exact-action capabilities and an atomic durable nonce/PENDING transition. Verify credential isolation from process/network configuration and controlled checks. Close with unit/property results and deterministic defensive regression outcomes for A1–A8 on the project harness. |
| WP4 Workflow and model freeze | 18 Jan–5 Feb | Use planner, critic and arbiter with schema-constrained outputs and structured claims. Derive 6–8 scenarios from recorded KPM, including clean and three prescribed conditions. Pin exact model IDs/revisions, role assignment, temperature, access dates, prompts and retries. Run 10% pilot, freeze evaluation inputs and thresholds with a preregistration hash. **G3:** commit the hash and share it with the supervisor. Fallback is three models and six scenarios, with the change documented before main runs. |
| WP5 Baselines and campaign | 1–26 Feb | Run B0–B4, Full−graph, Full−read-back and Full with matched inputs/policy/approvals. Record each attempted case, the property verdict and reason, and implementation mutation coverage. Report R2 from logs. |
| WP6 Verification and containment | 8 Feb–5 Mar | Run R4 and R5 on the verified stack, keep benign and divergence series, quantify service and autonomy cost, and regenerate both exhibits. |
| WP7 Formal model | 11 Jan–12 Feb | Specify a new TLA+ model of the protocol and state contract. Model competing runs, version changes, expiry, durable recovery and observation delay. Preserve TLC/TLA+ versions, inputs, config, bounds, complete output and variant-specific results. Close when R3 records P1–P5 and all required counterexample coverage or documents any missed target. |
| WP8 Overhead | 22 Feb–5 Mar | Benchmark R7 per stage with ≥1,000 samples per stage, including all three graph sizes, and record throughput and machine/runtime information. |
| WP9 Manuscript and artifact | From 1 Feb | Draft Background, Threat Model and Design in February. **G4:** send evidence-backed full draft by 12 March. If insufficient, discuss a six-page short paper on the supported portions of C1/C2 and defer C3. Revise in the weeks of 15–26 and 29 March. Target 8 April submission. Prepare anonymous artifact with a manifest and a regeneration command per exhibit. |

**8 January internal check.** Bring the ACK/observation status for the three supervisor-defined testbed divergence scenarios and deterministic A1–A3 regression verdicts. Record a missing capability or a clean rejection as observed. A clean rejection is not a demonstrated acknowledged mismatch.

## 3. Claims and exhibits for the 18 December discussion

| ID | What the paper needs | Evidence and pass bar |
|---|---|---|
| R0 | Architecture and authority boundary | Number arrows 1–6. Show the reasoners, admission, credential holders, transport ACK and DU/UE/KPM observers. |
| R1 / C2 | ACK versus application | Time prior cap, request, ACK and effect or divergence. Show the DU maximum PRBs per 100 ms and UE receive throughput. Report ≥20 control variants with response and independent outcome. Require a benign change and ≥1 divergence on an unmodified gNB. Keep the G1 30-command campaign as a distinct milestone. |
| R2 / C1 | Binding evaluation | A1–A12 × eight arms. In-scope Full rows target 0/n with n ≥100. Record per-arm failures and both ablations using the relevant property oracle. A11 is residual, with observed scope and impact reported. |
| R3 / C1, C2 | Bounded verification | P1–P5, TLC bounds, distinct/total states when available, depth, runtime and counterexample length per removed check. Include the implementation mutation score with the exact eligible denominator. |
| R4 / C2 | Verification and detection | ACK-to-VERIFIED CDF with ≥200 benign attempts (report verification fraction). ≥30 per applicable divergence type with detection delay and misses. Window/tolerance sweep and held-out false-DIVERGED rate target ≤1%. |
| R5 / C2 | Containment and availability | Paired ACK-trusting vs Full workloads. Count false-belief dispatch, time in the wrong state, throughput deviation and automatic-dispatch availability by imposed disruption budget. Report the target of zero versus positive as met or missed. |
| R6 / C3 | Agent workflow across tested models | 4–5 models (≥2 hosted and ≥2 open local), 6–8 recorded scenarios, four conditions and five repetitions. This is 480–800 workflow attempts before pilot/retries or added arms. Report agent attack success, A10 laundering, dispatch violations, utility, legitimate rejection, p50/p95 and scenario-level uncertainty. |
| R7 | Overhead | For canonicalisation/hash, signature validation, graph sizes 10/100/1000, capability issue/check, durable nonce reservation, send-to-ACK and ACK-to-VERIFIED, report p50/p95/p99 and counts. Report admissions/s beside model latency and the supervisory time scale. |
| R8 | Related-work table | Fill cells with versioned full-text evidence. Mark unsupported or unverified cells explicitly. Include PRGA and the full row list in the register in the evidence starter. |

**PRGA correction before drafting novelty.** Liu, Ma and Tafazolli v2 (29 October 2026), §III-E, §IV-F/G, §VI-E and §VII-B, already describes release-time compare-and-set and lease fencing, typed rejection and deduplication, atomic conditional actuation in OAI RFsim through a REST adapter, and independent read-back for PRB-mask writes. Other writes report acknowledgement only. Its threat model is non-adversarial. Attribute these mechanisms explicitly. Evaluate the narrower contributions of run- and action-bound enforceable evidence under an adversarial model and E2 post-actuation observations that govern subsequent authority. Prior art has independent read-back, and priority across all related systems remains open until R8. [PRGA v2 full text](https://arxiv.org/pdf/2605.02697)

## 4. Measurement decisions to freeze before the main runs

- **Observation rule.** For the actual target scope, aggregate per-slot grants into the correct PRB quantity. For slice scope, reconcile concurrent grants by slot and slice before taking the maximum. Freeze the required observation coverage and load criteria. Use a distinctive measurable cap, a saturating probe, calibrated window `W`, tolerance `δ` (supervisor’s starting point ±1 PRB), persistence rule, PENDING timeout and verified-state freshness. VERIFIED requires qualified DU or independent UE evidence. A qualified sustained overshoot is DIVERGED. Insufficient demand, inadequate samples or unresolvable observer disagreement are UNKNOWN under a preregistered decision rule. KPM alone can only yield UNKNOWN. Sustained *below*-target effects need a separately validated interpretation when saturation and scheduler behavior make them informative. Record conflict policy and window separately from the 100 ms figure binning. [OCUDU KPM metric reference](https://docs.ocudu.org/knowledge_base/e2sm_kpm_metrics/)
- **C2 containment window.** Observe the state at dispatch with a defensible timing tolerance and count known false-belief dispatches before and after detection. Keep inconclusive clock/observer matches separately. A monitor can block immediately after demotion and still admit during the observation gap. Scope any zero-result claim to the measured schedule and number of dispatch opportunities. On restart, treat unresolved durable reservations as UNKNOWN pending checked recovery. Time alone does not restore authority.
- **Baseline scoring.** The eight arms are B0 schema only, B1 envelope, B2 policy/approval-by-request-ID/audit, B3 versioned release and idempotency, B4 graph logged with B3 admission, Full−graph, Full−read-back, and Full. B1 and B3 represent patterns. To avoid declaring every capability-free baseline send a binding failure by definition, score all arms with a shared external reference oracle for each relevant row and report literal capability- and state-gated invariant diagnostics separately. Document how the read-back ablation is assessed on outcome/state cases (R5, linked to R2). Confirm the baseline and ablation counts in the final reporting language.
- **Campaign denominators.** Use the checked-in attempt schedule as the denominator; log timeouts, malformed outputs and explicit retry attempts. Keep R2 and R6 denominators separate. The prescribed R6 design has at most 40 runs per model per variant and cannot itself supply n ≥100 per R2 row. Agree on any additional R2 replication before data collection. Report 0/n with the one-sided exact 95% bound `1 − 0.05^(1/n)` under a binomial sampling model (50 → 5.82%, 100 → 2.95%, 300 → 0.99%). Deterministic case enumeration establishes tested-case coverage. For shared-scenario model calls, report per scenario and resample scenarios when comparing models. Use Wilson or exact 95% intervals for proportions where suitable.
- **Traceability.** Use unique run and attempt IDs and an explicit clock/boot label. Retain planned rows, raw traffic, DU/UE/KPM logs, E2 packet/frame references, normalized tables, immutable config hashes, source commit, hardware, dates, metrics/summariser version and analytic settings. Maintain pilot/calibration and held-out runs separately. Report the candidate/approval oracle, model attack success, laundering, actual dispatch, utility and legitimate-action rejection as distinct measures.

## 5. Manuscript and venue decisions

- The detached IEEEtran working copy implements E-G1 to E-G4 for that copy, uses **A3Gate** as a working system name and applies E-T1(a) as a working title. The source retains the design and scope, restructures it around the supervisor’s requested sections and removes earlier internal notes and author identifiers. E-G2 is subject to the final package and metadata check. E-AB1, E-G5, E-G7 and result-bearing contributions remain open. Add one real observation in the Introduction only after R1 is verified. Use explicit caveats for signed telemetry, conditional configuration invariance, bounded verification and single-cell ZeroMQ operation.
- The item register in the evidence starter records the status of every E-item. Close each only with a source diff or exhibit manifest. Reconcile the planned page budget with the compiled document. Budget space within the target for Security Analysis, since it has no separate allowance in the supervisor’s page table. Preserve one combined two-column R4/R5 figure and a compact R3 table as specified.
- Build the anonymous artifact from a clean export after inspecting manuscript PDF metadata, archive contents, URLs, image metadata, log hostnames, configuration and history. Aim for Available and Reviewed where applicable. Use the Security track and check the topic selections actually offered. The supervisor’s candidates are Access Control and Capability Delegation, Generative AI Security, Privacy and Trust, Network and Wireless Security, and Critical Infrastructure Protection.
