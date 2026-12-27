# Reproducing the A3Gate results

Use the commit containing the [working paper](manuscript/A3Gate_Public_Reproduction.pdf) you are reviewing. Save the full commit ID with your output. The public check runs on Linux without a radio, Docker, sudo or a live controller. It uses temporary databases. It makes no network requests.

## Start from a clean checkout

Use CPython 3.12 with SQLite and the Python cryptography package. The development environment used Python 3.12.16 and cryptography 50.0.0. The laptop used Python 3.12.3 and cryptography 41.0.7 for the local policy test. Python 3.12.3 ran the subsequent helper comparison. The following example installs the development dependency in a temporary virtual environment.

~~~bash
git clone https://github.com/Sudarson2021/pst2027-280-a3gate.git
cd pst2027-280-a3gate
git rev-parse HEAD
sha256sum --quiet -c SHA256SUMS
work=$(mktemp -d)
python3.12 -m venv "$work/venv"
"$work/venv/bin/python" -m pip install 'cryptography==50.0.0'
"$work/venv/bin/python" -IB experiments/reproduce_public.py --figure-dir "$work/series"
git status --short
~~~

With dependencies already installed, run `python3 -IB experiments/reproduce_public.py` from the repository root. Omit `--figure-dir` to skip exporting the three plotting CSVs. The command refuses to overwrite an existing export directory. A successful run ends with `PASS`. A skipped upstream helper is labelled explicitly.

## What this checks

| Evidence | Check | Scope |
|---|---|---|
| [Figure 2 inputs](evidence/wp1/r1_benign_20261217.json) | Verify all three CSV digests. Recompute the four peak grant widths of 48, 10, 26 and 48 PRBs and median UE payload rates of 25.392, 6.048, 14.880 and 26.112 Mbit/s from complete bins. | Derived series. The packet captures remain private. |
| [Benign matrix](evidence/wp1/r1_benign_matrix_20261217.json) | Check all 20 directed transitions exactly once, with the recorded ACKs and effects. | One sequence in one lab. |
| [WP2 holdouts](evidence/wp2_replication_20261218.json) | Add the two published verdict distributions. The total is 99 VERIFIED, one UNKNOWN and zero DIVERGED. | Aggregate check. Raw replay requires the original lab archives. |
| [WP2 scorer](experiments/wp2_frozen/wp2.py) | Run the unchanged scorer against generated log lines, packet times and E2 joins. Check all 50 verdicts and reasons. | Synthetic only. One invented overshoot exercises the divergence branch and two cases have insufficient evidence. None belongs in the holdout counts. |
| [D2 paired analysis](evidence/r1_d2_attribution_laptop_20261220.json) | Rebuild the overlap using the published excluded and blocked pairs. Of 98 pairs, 95 qualified and were reserved, one qualified and was blocked, one was unknown and reserved, and one was unknown and blocked. | Reuses the two WP2 runs. This cannot establish a second writer. |
| [WP3](docs/wp3-release-audit.md) and [WP7](docs/wp7-mutation-plan.md) | Match the process handoff, recovery and implementation boundary reports byte for byte. Run the regression tests, including the paired cases and WP8 timing calculations. | Local synthetic decisions and archived timings. Fresh timing samples will vary. |
| [D4 local](evidence/r1_d4_local_20261220.json) | Recreate 113 cases, reopen their databases and compare the report byte for byte. Five were reserved, 98 failed policy and ten failed schema checks. | No request left the local test. |
| [D4 integer reference](#standalone-integer-reference) | Reconstruct the field audit manifest and compare quota widths by proposal and by distinct message. | Standard library for the archived comparison. Running the two primitive encoders is optional. |
| [D4 fixed message](#fixed-message-reference) | Reconstruct the complete message for one synthetic tree and compare both archives by length and digest. | Retrospective, standard library only. No header, E2AP or radio execution. |

## Optional D4 helper replay

The separate [helper comparison](evidence/r1_d4_prepack_20261220.json) uses a pinned upstream Python file. Run the following in the same shell as the clean checkout example. Only the download needs network access.

~~~bash
curl -fsSL https://raw.githubusercontent.com/srsran/oran-sc-ric/621ade26251f69a4ad079ba98bb708d8e5aeeb98/xApps/python/lib/e2sm_rc_module.py -o "$work/helper.py"
printf '%s  %s\n' 5f9ae0e6b8547ec7a85a79233e08e270bf9c0625931d3f6af6e6f033edd677ee "$work/helper.py" | sha256sum -c -
"$work/venv/bin/python" -IB experiments/reproduce_public.py --helper "$work/helper.py"
~~~

The replay checks the file digest again before isolating the dictionary construction. It preserves 0 through 100 and maps −1 to 0 and 101 to 100. Two additional controls check the minimum against the maximum. A recorded maximum of 100 cannot distinguish an original proposal of 100 from one of 101. The monitor and helper are separate paths. This test stops before ASN.1 encoding. It does not run DU code or show a radio effect. Live D4 remains open.

The [laptop record](evidence/r1_d4_prepack_laptop_20261220.json) identifies the earlier private kit and the reported digest. The public check reconstructs the four-entry manifest from recorded digests and checks the report bytes. Original runtime logs, the DU source digest check and the previous lab archive verification belong to the [lab procedure](docs/experiment-runbook.md#d4-before-message-packing). Repeated inputs on a second host do not expand the sample size.

## Schedule and approval checks

Run from a public checkout with Python 3.12 and cryptography.

~~~bash
python3 -IB experiments/test_r1_d4_writer_review.py -v
python3 -IB experiments/r1_d4_writer_review.py
~~~

The [comparison](experiments/r1_d4_writer_review.py) checks that the two published schedules agree and uses the 50 positions once. Each position has six choices. One reproduces the original quota, four replace it with another allowed quota and one uses 101%. The 50 unchanged controls all use the same schedule. Each synthetic position has its own run label. The program evaluates the writer's length, quota set and restoration rule on the whole vector. It separately calls WP3 issuance twice for the selected command, first with the original approval and then with a matching approval. It checks each position before comparing the [grouped report](evidence/r1_d4_writer_review_20261227.json). Fresh keys and signatures stay in memory.

The public replay uses a transcription of the guard. The [lab check](docs/experiment-runbook.md#d4-schedule-and-approval-checks) additionally verifies the syntax against the pinned writer and the input path to the pinned helper. Neither mode imports the writer or sends a request. The separate collector file check and operational deployment are outside the synthetic comparison.

## Command order

Use Python 3.12 with cryptography. Both commands run offline using public inputs.

~~~bash
python3 -IB experiments/test_r1_d4_order.py -v
python3 -IB experiments/r1_d4_order.py
~~~

The [program](experiments/r1_d4_order.py) reconstructs the preceding writer review manifest using the [reported transcript](evidence/r1_d4_writer_review_laptop_20261227.json) and public results. Only the [laptop option](docs/experiment-runbook.md#d4-command-order) reads the original four files. It then creates 50 synthetic chains with fresh keys and one run label per position. The expected IDs are fixed before any swaps. The program calls WP3 validation directly. It has no reservation ledger or dispatch path.

There are 50 × 49 / 2 = 1,225 unordered pairs. Equal quotas account for 5 × (10 × 9 / 2) = 225. Of the 1,000 other pairs, 40 move a different quota to the last position. All pairs preserve quota frequencies. These comparisons share the same 50 records. The [table](docs/january-review.md#does-approval-fix-the-order) reports counts across this finite set.

The [reference](evidence/r1_d4_order_20261227.json) includes a SHA-256 digest of ordered rows. Each row is a compact JSON array followed by LF, with one-based indices i and j in increasing lexicographic order, quota-vector equality, schedule result, then results at i and j. Each result triple covers approval alone, whole chain and whole chain with the fixed expectation. The program checks each row and compares the full report byte for byte.

## WP2 command attribution

Run `python3 -IB experiments/test_r1_d4_attribution.py -v` and `python3 -IB experiments/r1_d4_attribution.py`. The reader reconstructs the order manifest, verifies the paired CSV and recomputes verdicts from its two bins per command. The [laptop procedure](docs/experiment-runbook.md#wp2-command-attribution) also checks the original order files and both archived WP2 runs.

For a matching group of size *n*, there are *n* × (*n* − 1) directed links to other records. With a single UNKNOWN in the entire table, only the group containing that record contributes different verdicts, in 2 × (*n* − 1) directions. The [result](evidence/r1_d4_attribution_20261227.json) counts possible associations under the chosen fields. The experiment reuses the original 100 observations.

The public check also reconstructs the [attribution manifest](evidence/r1_d4_attribution_laptop_20261227.json). To compare the original four files, pass `--attribution-archive` with the private directory generated at `8ec07a9`.

## WP3 offline adapter

Run `python3 -IB experiments/test_wp3_plan_adapter.py -v` and `python3 -IB experiments/wp3_plan_adapter.py`. The [five conditions](docs/january-review.md#can-a-valid-command-belong-to-the-wrong-run) use 100 synthetic commands each and the fixed quota order of the two holdouts. Each command has its own temporary database. The experiment compares reopened local records with the retained signed assignments and checks the resulting [counts](evidence/wp3_plan_adapter_20261227.json) byte for byte. Keys and temporary databases are discarded.

The original [laptop procedure](docs/experiment-runbook.md#wp3-offline-adapter) also compares the prior attribution files. No lab services, credentials or live radio are required.

The [laptop verification record](evidence/wp3_plan_adapter_laptop_20261227.json) includes the transcript lines and hashes needed to reconstruct the four-entry manifest. Run `python3 -IB experiments/test_wp3_plan_adapter_receipt.py -v` to check the reported digest, prior evidence link, outcomes and experimental scope. The tests use the public reference table. Only the operator had access to the original laptop files.

## Review saved receipts

Use these commands to reproduce the [three-method comparison](docs/january-review.md#local-receipt-recovery) with Python 3.12 and its standard library. They start no workers and require no private files.

~~~bash
python3 -IB experiments/test_wp3_storage_review.py -v
python3 -IB experiments/wp3_storage_review.py
~~~

The checker reconstructs the reported laptop manifests from the [recovery](evidence/wp3_receipt_recovery_laptop_20261227.json) and [storage](evidence/wp3_receipt_storage_laptop_20261227.json) transcripts, the recorded test format and the byte-matched public tables. It checks the overlapping 20 one-commit cases before counting that method once. In the first row after the record commit, expect 0, 5 and 0 stored signatures for reply only, one commit and two commits. Each of the three methods produced five verified replies on normal completion.

The original laptop operator can also [compare the four storage files](docs/experiment-runbook.md#wp3-final-storage-check). Manifest agreement checks file consistency. It does not authenticate a machine or establish deployed authority.

## Receipt storage control

The [laptop receipt](evidence/wp3_receipt_recovery_laptop_20261227.json) links the completed run at `35a5e74` to the [40 original cases](evidence/wp3_receipt_recovery_20261227.json). The following public commands reconstruct the reported four-entry manifest and compare one commit with two while holding signing time fixed.

~~~bash
python3 -IB experiments/test_wp3_receipt_storage.py -v
python3 -IB experiments/wp3_receipt_storage.py
~~~

The second command launches 40 disposable workers for 20 matched conditions. Compare the stored signatures immediately after the first commit (5 and 0) and just before the reply (5 and 5). The [result table](evidence/wp3_receipt_storage_20261227.json) stores both outcomes in each row. The public run needs no laptop files. See the [original-file comparison](docs/experiment-runbook.md#wp3-receipt-storage-control) and [interpretation](docs/wp3-release-audit.md#receipt-storage-control).

## Receipt recovery

The [laptop transcript](evidence/wp3_signed_link_laptop_20261227.json) reports a byte match for the 35-attempt outcome table and verification of all five saved signatures. The keys, proofs and seven-entry manifest vary across executions. The public check compares the reported counts with the signed development example. An operator with the original files can also [verify the laptop archive](docs/experiment-runbook.md#wp3-receipt-recovery).

~~~bash
python3 -IB experiments/test_wp3_receipt_recovery.py -v
python3 -IB experiments/wp3_receipt_recovery.py
~~~

The second command runs 40 local cases under temporary directories. Each uses a new worker and database. Only disposable child processes exit at the specified points. Expect ten committed records per method across the two interrupted post-commit conditions. The same-transaction variant retains ten matching signatures. The reply-only variant retains none. Normal runs verify each method's replies separately. All results must match the [published table](evidence/wp3_receipt_recovery_20261227.json) byte for byte. [Interpretation](docs/wp3-release-audit.md#receipt-recovery).

## Signed local receipts

First verify the checkout against `SHA256SUMS`. The [saved example](evidence/wp3_signed_link_20261227/) contains only synthetic signed events, public keys, assignments, worker signatures and a result table. The first command checks the saved signatures without creating workers. The second runs the tests. The third performs a new local experiment.

~~~bash
python3 -IB experiments/wp3_signed_link.py --verify evidence/wp3_signed_link_20261227
python3 -IB experiments/test_wp3_signed_link.py -v
python3 -IB experiments/wp3_signed_link.py
~~~

To retain a fresh example, use `--output /path/to/new-directory` on the third command. Verify it later with `--verify /path/to/new-directory`. The new directory must not exist. A repeat generates different keys and signatures. Compare only `results.json` byte for byte. The [laptop wrapper](docs/experiment-runbook.md#wp3-signed-local-receipts) does this and saves a manifest.

The verifier checks the five signed event chains, reconstructs the command bytes, verifies each gate assignment and checks the assigned worker's signature. The operator must trust the source of the public keys. A self-contained example cannot establish a real identity. The recorded refusal counts are checked against the specified outcomes. Run the fresh experiment to exercise those paths. See [controls and limitations](docs/wp3-release-audit.md#signed-local-receipts).

## Transport receipt and overlaps

The [27 December receipt](evidence/wp3_transport_laptop_20261227.json) reconstructs the four laptop files from the transcript, script output format and public schedule. Their manifest matches the reported SHA-256. The check expands the anonymous spans for all four choices of transport fields and compares the published IDs and command digests across all 102 records.

~~~bash
python3 -IB experiments/test_wp3_transport_review.py -v
python3 -IB experiments/wp3_transport_review.py
~~~

Of 5,151 unordered comparisons, 55 share IDs and 52 share both IDs and digests. There are 2,450 comparisons within endpoint tuples. None of those share IDs. See [interpretation and limits](docs/wp3-release-audit.md#transport-comparison). The public check takes the reported spans as input. It cannot recover addresses or verify the private captures. The [optional file check](docs/experiment-runbook.md#wp3-transport-receipt) compares the original laptop files with the reconstruction.

## Archived transport comparison

The [23 December laptop review](evidence/wp3_writer_authority_laptop_20261223.json) checked the original five handoff files and all 102 historical request and ACK pairs. The public receipt checker reconstructs the five entries in `authority.sha256` from the operator transcript and public records. It compares the manifest digest and all grouping results. It reads no private files by default.

~~~bash
python3 -IB experiments/wp3_transport_scope.py
python3 -IB experiments/test_wp3_transport_scope.py -v
~~~

To check the original review files too, append `--authority /path/to/original/review` to the first command. Its file checks are specific to that execution. A new review with a different timestamp will have a different digest.

The tests use invented transport fields. They check endpoint reversal, direction-specific changes, reuse of earlier tuples, missing or reordered records and redaction. The [private replay](docs/experiment-runbook.md#wp3-archived-transport-comparison) uses the same previously paired requests. The [analysis plan](docs/wp3-release-audit.md#transport-comparison) explains why distinct records cannot prove dispatch authority.

## Writer authority review

The [laptop record](evidence/wp3_byte_handoff_laptop_20261223.json) preserves the reported environment, names of the nine passing tests, summary and file digests. The two JSON files are identical to the public report. Together these inputs reproduce the reported five-entry manifest. An operator with the original directory can add `--handoff /path/to/folder` to the second command to check those files directly.

~~~bash
python3 -IB experiments/test_wp3_writer_authority.py -v
python3 -IB experiments/wp3_writer_authority.py
~~~

The public commands verify the reconstruction and compute [group sizes](evidence/wp3_writer_authority_20261223.json) for five ways to identify the same 102 historical requests. They use the earlier field check and its published acceptance criteria. They read no captures and do not query Docker. The [interpretation](docs/wp3-release-audit.md#can-the-fields-identify-the-writer) separates record matching from permission to send a command.

For a synthetic E2AP decoder test, install `pycrate==0.8.1` in a temporary Python 3.12 environment and use that interpreter to run `-IB experiments/test_wp3_writer_authority.py --synthetic`. It substitutes invented frames for the private capture reader, exercises the 50 + 50 + 2 schedule and changes one message, a paired identifier, and an ACK in separate controls. The [lab procedure](docs/experiment-runbook.md#wp3-writer-authority) checks archived frames and can also take a separate read-only sample from two known services.

## WP3 approval to writer

Run these checks from the repository root in the Python environment described above. The [worker](experiments/wp3_byte_writer.py) uses a local pipe and a temporary SQLite database. No lab files, credentials or services are required.

~~~bash
python3 -IB experiments/test_wp3_byte_handoff.py -v
python3 -IB experiments/wp3_byte_handoff.py
~~~

The [default run](experiments/wp3_byte_handoff.py) uses an eight-byte header and reconstructs each 79-byte message from the fixed Format 1 layout. It checks both against the published codec digests. It generates fresh keys, signs the synthetic inputs and launches a separate recording process for each attempt. The script compares its complete output with the [reference report](evidence/wp3_byte_handoff_20261222.json).

For an independent rerun with the pinned upstream packer, use the [optional codec setup](#optional-d4-codec-replay) below. Replace the final wrapper invocation inside its subshell with these lines.

~~~bash
"$D4_PYTHON" -m pip install 'cryptography==50.0.0'
bash experiments/review_wp3_byte_handoff.sh "$work" "$work/lib"
~~~

The wrapper runs the tests and both modes. The encoder mode checks the five upstream file digests, packs and decodes one pair per quota and requires exact agreement with the fixed bytes. It then uses those encoder outputs in the same cases. Both reports must match byte for byte. The local manifest also covers the environment, tests and summary, so its digest varies with execution time.

Expect five new receipts in 51 sequential attempts and one receipt in a separate two-worker check. Count the two modes once. The [case table](docs/wp3-release-audit.md#recording-the-received-bytes) explains why a duplicate shows one existing receipt even though it added none. A local receipt leaves the target PENDING. No E2AP request or radio observation follows.

## D4 approval and encoding

The [46-case trace](evidence/r1_d4_trace_20261222.json) links the synthetic WP3 approval to one fixed E2SM-RC Format 1 fixture. The development run used Python 3.12.16, cryptography 50.0.0 and the three [pinned packages](experiments/d4-requirements.txt). It produced the same report with the real packer and with archived output values.

The [laptop replication](evidence/r1_d4_trace_laptop_20261222.json) used Python 3.12.3, SQLite 3.45.1 and cryptography 41.0.7. The pinned codec packages were identical on both hosts. All seven tests passed and the wrapper compared the laptop trace byte for byte with the public report. Count the 46 cases once.

At [verification commit 946a6b8](https://github.com/Sudarson2021/pst2027-280-a3gate/commit/946a6b804cd342da2d5056c579c4d0ec786e44ab), the operator [confirmed the reconstruction](evidence/r1_d4_trace_archive_20261222.json) against the original laptop manifest and all four files. The public tests check the links between the two records. Only the operator comparison read the original directory. It added no cases.

- **Receipt check.** Run `python3 -IB experiments/r1_d4_trace_receipt.py` with the standard library alone. This reconstructs the laptop manifest from the transcript and public JSON. It also pairs the six substitutions with the corresponding clean approvals. The manifest digest checks consistency with the supplied transcript. It does not authenticate the machine or operator. To compare the files from the original run, append `--archive /path/to/original/output`. A new run will have a different time and manifest.
- **Public replay.** Run `python3 -IB experiments/r1_d4_trace.py` and `python3 -IB experiments/test_r1_d4_trace.py -v`. This repeats signing, validation, the adapter comparison and SQLite checks. It looks up the [archived codec values](evidence/r1_d4_codec_20261220.json) without running the upstream encoder.
- **Encoder replication.** Use the shell block in [Optional D4 codec replay](#optional-d4-codec-replay) below. Replace just the final line beginning with `bash experiments/` inside its subshell with these two lines. The first adds the signing library to the temporary environment.

~~~bash
"$D4_PYTHON" -m pip install 'cryptography==50.0.0'
bash experiments/review_r1_d4_trace.sh "$work/lib" "$work"
~~~

The encoder run verifies five upstream files before use. It packs and decodes ten synthetic header and message pairs using separate compiler instances of the same library. The check compares the header digest, all three quota fields, message length and full message digest against the fixed header and [independent message calculation](#fixed-message-reference). A pack-stage call in the archive replay means one lookup. In encoder mode it means one pack and round trip. The wrapper records the mode and environment separately from the deterministic report.

Both routes should reproduce five reservations, 25 approval mismatches, nine policy rejections, one schema rejection, one altered input and five output mismatches. Each case uses an isolated ledger. The event IDs are content digests and can recur across cases. The fixture regenerates keys and verifies signatures locally. It publishes no private keys or historical signatures. [Interpretation and limits](docs/january-review.md#what-the-adapter-checks).

## Optional D4 codec replay

The default public test checks the [archived codec report](evidence/r1_d4_codec_20261220.json) and its invariants. For an actual encode/decode pass, use these steps from the repository root. Setup uses the network to install three packages into a new virtual environment and retrieve five upstream files. The replay itself runs offline. If the pinned upstream tree is already available, use its `xApps/python/lib` directory as the first argument to the wrapper and omit the downloads.

~~~bash
(
  set -euo pipefail
  umask 077
  work=$(mktemp -d)
  sha256sum --quiet -c SHA256SUMS
  python3.12 -m venv "$work/venv"
  export D4_PYTHON="$work/venv/bin/python"
  "$D4_PYTHON" -m pip install -r experiments/d4-requirements.txt
  source_url=https://raw.githubusercontent.com/srsran/oran-sc-ric/621ade26251f69a4ad079ba98bb708d8e5aeeb98/xApps/python/lib
  mkdir -p "$work/lib/asn1"
  for file in e2sm_rc_module.py utils.py asn1/e2sm_rc_packer.py asn1/e2sm-v5.00.asn asn1/e2sm-rc-v5.00.asn; do
    curl -fsSL "$source_url/$file" -o "$work/lib/$file"
  done
  bash experiments/review_r1_d4_codec.sh "$work/lib" "$work"
)
~~~

The check requires all five files to match the digests in the [script](experiments/r1_d4_codec.py). It runs the upstream packer with the v5.00 schemas and tests both header and message with aligned PER. A second compiler instance from the same library decodes each value. The decoded structure must equal the encoder input and re-encode to identical bytes. The wrapper compares the complete report against the development reference, then writes a local manifest. Local manifests vary with execution time and commit.

Expect 103 sweep entries, 101 distinct messages, one constant header and two separate ordering controls. The messages for −1 and 0 are byte-identical, as are those for 100 and 101. The helper maps each pair to a common value before packing. This comparison tests neither a separate implementation nor the deployed DU. There is no E2AP transmission.

## Second ASN.1 decoder

The [laptop replication](evidence/r1_d4_codec_laptop_20261220.json) used asn1tools on both sides. The [second comparison](evidence/r1_d4_decode_20261220.json) uses pycrate to decode messages produced by the pinned asn1tools packer. To reproduce both checks, follow the optional D4 codec procedure above and substitute `experiments/d4-decode-requirements.txt` for `experiments/d4-requirements.txt`. Inside the same subshell, after the codec wrapper, run

~~~bash
bash experiments/review_r1_d4_decode.sh "$work/lib" "$work"
~~~

No private data is needed. If you hold the original 20 December laptop archive, append its directory as the third argument to verify its manifest and all four files. A fresh run has a different timestamp and is not a substitute for that archive.

The [script](experiments/r1_d4_decode.py) checks each header and message against the earlier report by length and SHA-256. Pycrate independently compiles the two pinned schemas. The script compares complete structures and all three ratios, then checks that the decoder consumed every bit. Expect 103 matches, one distinct header and 101 distinct messages. In a separate exploratory check at 20%, pycrate 0.8.1 raised `IndexError` when asked to re-encode the message. A matching report reproduces that limitation. If a result differs, preserve the output for review. The default public suite tests the report and comparison logic without running the optional codecs.

## Standalone OCUDU codec

This optional comparison requires a Linux C++17 compiler, the pinned OCUDU source including its bundled external headers, the five upstream files used above and a Python environment with both codecs. The development host used GCC 14.2.0 and Python 3.12.16. Use a trusted checkout of OCUDU revision `050a2bb72e1d794cd60570d809987c1fcda3e54b`. The script checks the digests of 11 translation units and five ASN.1 headers. Those checks do not cover every transitive dependency.

To reproduce, use the [codec setup](#optional-d4-codec-replay) with `experiments/d4-decode-requirements.txt` in place of `experiments/d4-requirements.txt`. Insert these commands inside the same subshell after the downloads and before the closing parenthesis. If the exact OCUDU checkout is available, pass its path in place of `"$work/ocudu"` and skip the Git commands.

~~~bash
git clone --no-checkout https://gitlab.com/ocudu/ocudu.git "$work/ocudu"
git -C "$work/ocudu" checkout --detach 050a2bb72e1d794cd60570d809987c1fcda3e54b
bash experiments/review_r1_d4_native.sh "$work/lib" "$work/ocudu" "$work"
~~~

The lab can append its original second-decoder evidence directory as the fourth argument. This checks the original files against the [laptop manifest reconstruction](evidence/r1_d4_decode_laptop_20261220.json). The default path needs no private evidence. The wrapper builds a standalone binary in a fresh evidence directory. It never starts the gNB, the UE or a controller.

The harness regenerates the 103 fixed input cases, checks each header and message against the first codec reference and passes only those synthetic bytes to OCUDU. It checks consumption, the native header fields and three decoded quota parameters, then compares the re-encoded bytes. For the reverse direction, it checks full pycrate structures and consumption and records the asn1tools result separately. An isolated interpreter also attempts pycrate encoding of the original 20% dictionary with no previous decode.

| Check on each host | Recorded result |
|---|---|
| OCUDU inputs | One constant header, 101 distinct messages, 103 proposals |
| OCUDU decoded ratios | All 103 triplets agreed |
| OCUDU re-encoding | 103 matching headers, zero matching message byte strings |
| OCUDU message lengths | 76 bytes for proposals −1 and 0, 77 for the other 101 |
| Pycrate reading OCUDU output | 103 full structure matches |
| Asn1tools reading OCUDU output | 103 ValueError outcomes |
| Fresh pycrate encoder, 20% only | IndexError |

A [matching report](evidence/r1_d4_native_20261220.json) reproduces the recorded discrepancies. This test cannot decide which encoding conforms to the standard or how the deployed radio handles a request. Preserve any unexpected result and the recorded environment. The default public test suite checks the archived counts and comparison logic without compiling OCUDU.

## Quota integer lengths

The [laptop replication](evidence/r1_d4_native_laptop_20261221.json) used Python 3.12.3 and GCC 13.3.0. The laptop wrapper reported an exact match to the public OCUDU report. The manifest digest in the replication record comes from the terminal output. The original executable and build log remain private.

To repeat the [field audit](evidence/r1_d4_lengths_20261221.json), continue in the same environment immediately after the standalone build. Use the exact directory printed by that build. In a fresh workspace containing one native run, use the following commands.

~~~bash
set -- "$work"/r1-d4-native-*
[[ $# == 1 && -d "$1" ]] || exit 1
bash experiments/review_r1_d4_lengths.sh "$work/lib" "$1" "$work"
~~~

Use only the binary you built from trusted source. The wrapper checks all six local files against their manifest and compares the native report with the published reference. The optional fourth argument `--original-laptop` also pins the manifest to the 21 December laptop run. Omit this flag for a new build.

The script regenerates the fixed grid and checks both messages in each pair against the archived lengths and SHA-256 digests. It compares complete decoded structures with pycrate 0.8.1, verifies that no bits remain and reads each short length determinant from the structured APER trace. It checks the determinant and value against the original bytes, then compares the four byte segments around the three fields separately, including padding. The parser is specific to these schemas and the observed short fields.

| Effective ratios (minimum, maximum, dedicated) | Cases | Content octets per field, asn1tools | Content octets per field, OCUDU | Message lengths in bytes |
|---|---:|---|---|---|
| 0, 0, 0 | 2 | 1, 1, 1 | 0, 0, 0 | 79 and 76 |
| 0, positive, 0 | 101 | 1, 1, 1 | 0, 1, 0 | 79 and 77 |

Across 103 pairs, 208 of the 309 ratio fields were zero. In these fields each encoder wrote a one-octet length determinant. Asn1tools followed it with one content octet and OCUDU with none. Each of the 101 positive values occupied one content octet on both paths. All four outside segments matched in every pair. The 208-octet difference counts proposals, including the two repeated message pairs. The grid contains 101 distinct inputs after mapping.

[ITU-T X.691 (02/2021)](https://www.itu.int/rec/T-REC-X.691-202102-I/en), clauses 11.4, 11.8 and 13.2, describes the integer encoding and the length rules. This audit locates the observed differences. It does not certify conformance, establish the cause of either library exception or measure a radio effect.

## Standalone integer reference

Run the following from the repository root with Python 3.12. The first command needs only the standard library. It also runs within the public suite. Neither command requires a lab, OCUDU build, upstream checkout or private archive.

~~~bash
python3 -IB experiments/r1_d4_integer.py
python3 -IB experiments/test_r1_d4_integer.py -v
~~~

The [laptop record](evidence/r1_d4_lengths_laptop_20261221.json) records the original commit and reported manifest hash. The four reconstructed entries reproduce that hash. The public replay checks the hashes of the archived reports and joins proposals in order. It groups by SHA-256 of the complete synthetic message separately for each encoder and verifies that both groupings agree. To regenerate the underlying traces, use the [field procedure](#quota-integer-lengths).

| Counting unit | Messages | Ratio fields | Zero | Positive | Asn1tools widths matching reference | OCUDU widths matching reference |
|---|---:|---:|---:|---:|---:|---:|
| Original proposal | 103 | 309 | 208 | 101 | 309 | 101 |
| Distinct message | 101 | 303 | 203 | 100 | 303 | 100 |

The two discarded duplicates contain three and two zero fields respectively. Each row summarises the same grid. The ratios within a message share the same controls. These counts cannot estimate a population failure rate.

**Reference calculation.** The pinned [v5.00 schema](https://github.com/srsran/oran-sc-ric/blob/621ade26251f69a4ad079ba98bb708d8e5aeeb98/xApps/python/lib/asn1/e2sm-rc-v5.00.asn#L241-L249) declares `valueInt INTEGER` without bounds. We apply [ITU-T X.691 (02/2021)](https://www.itu.int/rec/T-REC-X.691-202102-I/en), clauses 13.2.4 and 13.2.6(b), 11.8.3, 11.4 and 11.9.3.6. We interpret the leading bit in clause 11.4 as requiring a nonempty signed field. Our reference selects the smallest positive octet count n satisfying −2^(8n−1) ≤ value < 2^(8n−1). It writes that length in short form, followed by the signed contents. Zero therefore has a one-octet length determinant and one content octet. The archived width comparison uses the content count alone. The reference covers short lengths only.

**Optional fresh encoding.** This separate check compares the complete standalone INTEGER encodings from asn1tools and pycrate to the arithmetic reference. It uses no E2SM-RC message. The [development report](evidence/r1_d4_integer_20261221.json) records all 101 effective values and seven additional controls (−129, −128, −1, 127, 128, 255 and 256). The extra values test sign boundaries and are never supplied as quotas. Success here leaves the pycrate full-message encoding error and asn1tools reverse decoding error unchanged.

~~~bash
(
  set -euo pipefail
  work=$(mktemp -d)
  python3.12 -m venv "$work/venv"
  export D4_PYTHON="$work/venv/bin/python"
  "$D4_PYTHON" -m pip install -r experiments/d4-decode-requirements.txt
  bash experiments/review_r1_d4_integer.sh "$work"
)
~~~

Only the environment setup needs network access. If you have the original laptop length audit, pass that directory as a second argument to the wrapper to check all four private files. A new run has different timing and environment records.

## Fixed message reference

From the repository root, run the following with Python 3.12. No downloads, C++ compiler, ASN.1 libraries, radio services or lab files are needed.

~~~bash
python3 -IB experiments/r1_d4_message.py
python3 -IB experiments/test_r1_d4_message.py -v
~~~

To retain the output, run `bash experiments/review_r1_d4_message.sh "$(mktemp -d)"`. The lab can append the original 21 December integer evidence directory to check the private manifest and all four files against the [replication record](evidence/r1_d4_integer_laptop_20261221.json). The public check reproduces the manifest digest from its recorded entries. It cannot authenticate private observations.

**What the reference computes.** The [implementation](experiments/r1_d4_message.py) fixes the nested Format 1 tree from the [pinned helper](https://github.com/srsran/oran-sc-ric/blob/621ade26251f69a4ad079ba98bb708d8e5aeeb98/xApps/python/lib/e2sm_rc_module.py#L148-L172) and follows the [v5.00 schema](https://github.com/srsran/oran-sc-ric/blob/621ade26251f69a4ad079ba98bb708d8e5aeeb98/xApps/python/lib/asn1/e2sm-rc-v5.00.asn) at lines 52–73, 202, 241–298 and 861–884. Only parameter 12 varies. The minimum and dedicated ratios stay zero. The calculation takes the effective maximum alone and returns the length and SHA-256 digest of the complete E2SM-RC ControlMessage. It has no message template copied from either byte stream and calls none of the three codecs.

| Part of this fixture | Reference rule from [X.691 (02/2021)](https://www.itu.int/rec/T-REC-X.691-202102-I/en) |
|---|---|
| Sequence and choice | Clauses 19 and 23. Root alternatives only, with presence bits for the optional fields used here. |
| Collection counts | Clauses 11 and 20. Encode aligned 16-bit offsets from zero for the top list and from one for the nested lists. |
| Parameter IDs | Clauses 11 and 13. The 1-based ID offsets fit in one octet. The constrained length uses two bits. |
| Leaf contents | Clauses 11, 13 and 17. Use a short length and the fixed octets or the single signed octet for each quota. |

**Development disclosure.** We had seen the archived results before writing the reference. In the first implementation the OCTET STRING choice index was 3. A comparison at 20% exposed the mistake. The pinned schema puts BIT STRING at index 3 and OCTET STRING at index 4, counting from zero. We corrected the index and retained a regression test for that case. The grid is a retrospective check with a separate implementation. It is neither a blind holdout nor an external conformance assessment.

| Comparison against the [reference](evidence/r1_d4_message_20261221.json) | Asn1tools | OCUDU |
|---|---:|---:|
| All proposals | 103/103 | 0/103 |
| Distinct messages | 101/101 | 0/101 |

Each match requires the same length and digest. Every reference message is 79 octets. Each OCUDU message is already shorter at 76 or 77 octets. The earlier [field trace](#quota-integer-lengths) accounts for the length differences. The digests provide no new evidence of a semantic error. Both hosts recovered all original ratio triplets with OCUDU. The test does not cover the control header, E2AP, delivery, scheduler effect or other message trees.

The [laptop replay](evidence/r1_d4_message_laptop_20261221.json) at `6e3a0f7` matched the public report byte for byte. Nine tests passed. The same archived grid was used on both hosts. The next check reconstructs the laptop manifest from the recorded entries.

## Restart source coverage

Run `python3 -IB experiments/r1_d3_guard.py` and `python3 -IB experiments/test_r1_d3_guard.py -v` from the repository root. The first command verifies the D4 message record independently of the D3 calculations. It then links the [pilot](evidence/r1_d3_pilot_20261219.json) and [timing report](evidence/r1_d3_timing_20261219.json) by the original pilot manifest hash. The second command includes synthetic boundary controls. Both use Python 3.12 and the standard library.

The [timing calculation](evidence/r1_d3_guard_20261221.json) places the first matching source packet 694.172123 ms after the baseline marker and the stop request 34,238.138763 ms after that marker. Their difference is 33,543.966640 ms. The last observed source packet was 3,520.933640 ms before the stop. Therefore all 35 complete 100 ms bins immediately preceding the stop were empty at this capture point. The rule includes the left edge and excludes the right edge. A packet exactly 3,500 ms before the stop would leave only 34 empty bins.

A diagnostic check ending 50 ms before the stop would also see zero source packets in both bins. That is a retrospective observation based on packet timestamps. It does not measure whether an online observer could process those packets in time. The 45 s rehearsal and 5 s reserve were planning assumptions at this stage. The retrospective check generated no load, restart or quota change. The [private replay](docs/experiment-runbook.md#d3-source-coverage-before-restart) checks the exact archived streams. Its overlapping windows are diagnostic and leave the original trial inconclusive.

Run `python3 -IB experiments/r1_d3_rehearsal.py` to verify the [reported replay](evidence/r1_d3_guard_laptop_20261221.json) against the reconstructed manifest and timing arithmetic. The 17,166.044640 ms from ACK to stop allow 171 complete 100 ms bins after the 50 ms guard, yielding 170 overlapping pairs. The actual stop failed the provisional check. Across all pairs, 134 of the 135 early passes ended in the low band and one ended UNKNOWN. The 35 consecutive empty bins formed 34 empty pairs. These counts describe one pilot. The public check cannot reconstruct packet arrivals from summary data.

Run `python3 -IB experiments/test_r1_d3_rehearsal.py -v` for synthetic packet, deadline, session and scoring controls. The [lab procedure](docs/experiment-runbook.md#d3-virtual-marker-rehearsal) is separate and never starts during public reproduction. With a completed private rehearsal, check `(cd "$out" && sha256sum -c rehearsal.sha256)` and run `python3 -IB experiments/r1_d3_rehearsal.py --replay "$out"` from the repository. This reuses the saved in-process timing record and repeats the final scoring. Offline replay cannot reproduce the original observation latency.

The [rehearsal preflight](evidence/r1_d3_preflight_20261221.json) ended before the tunnel probe and produced no latency sample. Run `python3 -IB experiments/r1_d3_session.py` to verify the public record against the pilot and guard summaries. Run `python3 -IB experiments/test_r1_d3_session.py -v` for offline tests of historical releases, changed sessions, partial observations and file integrity. Only the laptop can validate the private stop files with `python3 -IB experiments/r1_d3_session.py --check-stop`. The [optional tunnel check](docs/experiment-runbook.md#d3-session-review) is separate from public reproduction.

## Released session diagnostic

Run `python3 -IB experiments/r1_d3_recover.py` to reconstruct the [session manifest](evidence/r1_d3_session_20261221.json) from the four reported file hashes, check the serialised diagnostic and verify its link to the stopped rehearsal. The hashes were reconstructed from the operator transcript. This checks consistency with the reported digest. Only the original laptop can check the private files themselves.

Run `python3 -IB experiments/test_r1_d3_recover.py -v` for offline tests of changed identity, renewed delivery, stop ordering, timeout handling and replacement session checks. Both commands leave the radio untouched. The [lab recovery](docs/experiment-runbook.md#d3-recovery-of-the-released-lab-pair) requires explicit invocation.

Run `python3 -IB experiments/r1_d3_attachment.py` to check the [recovery summary](evidence/r1_d3_recovery_20261221.json) against the prior session record. The laptop reported zero replies before shutdown and five replies with ten fresh grant lines after reattachment. The recovery manifest digest and setup capture digest are operator-reported. Public checks cannot authenticate the private files or establish current connectivity.

Run `python3 -IB experiments/test_r1_d3_attachment.py -v` for temporary-file and simulated session tests. The [load-only procedure](docs/experiment-runbook.md#d3-virtual-marker-rehearsal) checks all twelve recovery files on the laptop. It is excluded from public reproduction. The original rehearsal code and its stopped preflight remain available at `9bcb3d7`.

## Completed D3 load-only rehearsal

Run `python3 -IB experiments/audit_r1_d3_rehearsal.py` from a clean checkout. The [operator summary](evidence/r1_d3_rehearsal_20261221.json) uses nanoseconds relative to the virtual marker. The public check verifies the recovery link, timing arithmetic, bin qualifications, reported reserve and scope. It cannot recover the private packet sequence or measure the original observer latency again. Run `python3 -IB experiments/test_audit_r1_d3_rehearsal.py -v` to exercise a synthetic archive, including binary packets, tabular exports, grant logs and a separate negative case with inadequate demand in the last 50 ms.

To verify the [source trace](docs/experiment-runbook.md#d3-rehearsal-audit-and-ue-scope), use a local checkout of [OCUDU at 050a2bb](https://gitlab.com/ocudu/ocudu/-/tree/050a2bb72e1d794cd60570d809987c1fcda3e54b). Run `python3 -IB experiments/audit_r1_d3_rehearsal.py --ocudu /path/to/ocudu`. This matches 12 file digests. It neither runs the implementation nor establishes which code the bench executed.

On the original laptop only, `bash experiments/audit_r1_d3_rehearsal.sh` checks the private manifest and the four JSON files reconstructed from the transcript. The raw capture reader checks the TShark exports and the original scorer reuses the recorded observer. The audit reports the five disjoint 50 ms counts and all 50 reserve counts. Run this in a free terminal without sudo. No active session is needed.

Run `python3 -IB experiments/r1_d3_archive_record.py` for the [laptop audit](evidence/r1_d3_archive_20261221.json). The five disjoint 50 ms counts are 183, 182, 182, 183 and 182. Adding adjacent pairs starting at the first and third bins gives the early counts of 365 and 365. Starting at the second and fourth gives the final counts of 364 and 365. The 50 following 100 ms bins sum to 18,226 datagrams. At 1,200 bytes each this is 34.99392 Mbit/s over five seconds. The script checks the reported audit manifest against reconstructed file hashes. The packet totals at the two interfaces are separate counts and do not estimate loss.

## Archived control frame comparison

Run `python3 -IB experiments/r1_control_frames.py` to check the fixed D4 reference grid and `python3 -IB experiments/test_r1_control_frames.py -v` for synthetic frame and manifest tests. These commands require no private data. The [laptop procedure](docs/experiment-runbook.md#archived-control-frame-comparison) uses the earlier captures with TShark and does not require a running UE. Keep the already reviewed ACK and scheduler outcomes separate from the byte comparison.

The [operator record](evidence/r1_control_frames_20261221.json) reports a match for every scheduled row. Run `python3 -IB experiments/r1_control_fields.py` to reconstruct the earlier report from those totals and both schedules, compare its digest with the reconstruction and check the 99/1/0 WP2 split. This is a consistency check. The file hashes for the reconstruction are derived from the transcript. Only the laptop procedure compares them against the original private manifest. Neither the public report nor the synthetic tests replay private traffic.

## Archived control fields

Run `python3 -IB experiments/test_r1_control_fields.py -v` for the metadata, transport layout and field selection checks. To exercise both codecs on synthetic examples, follow [optional D4 setup](#optional-d4-codec-replay) with `experiments/d4-decode-requirements.txt` in place of `experiments/d4-requirements.txt`. In that subshell run

~~~bash
"$D4_PYTHON" -IB experiments/test_r1_control_fields.py --example "$work/lib"
~~~

This exercises five scheduled values on Ethernet and both Linux cooked layouts using synthetic data in memory. Three additional controls test trailing bytes, a different quota and a different requestor. A separate synthetic test uses temporary pcap records for the full 50 + 50 + 2 schedule with simulated joins. The [lab procedure](docs/experiment-runbook.md#archived-control-fields) checks the same decoder on the original pairs. The [reported laptop run](evidence/r1_control_fields_20261221.json) decoded all 102 requests and matched the paired ACK identifiers. The 20% and 100% maxima occurred 21 times each. The other three occurred 20 times each. These are repeated in-range commands. No original out-of-range proposal can be inferred from a decoded maximum.

## Paired WP2 effect replay

Run `python3 -IB experiments/r1_paired_effects.py` to verify the [four reconstructed files](evidence/control_fields_reconstructed/), regenerate all 102 field rows from the schedules and rescore the two public post-ACK observations for attempt 34. Run `python3 -IB experiments/test_r1_paired_effects.py -v` for the synthetic and consistency tests. The four files reproduce the laptop manifest digest. This verifies transcription and schedule agreement. Packet-level validation still requires the original captures.

The [lab procedure](docs/experiment-runbook.md#paired-wp2-effect-replay) produced the [50-row table](evidence/wp2_paired_20261222/paired.csv). With that table, `python3 -IB experiments/r1_paired_effects.py --table evidence/wp2_paired_20261222/paired.csv` recomputes the post-ACK scores. Each row has a position, a common decoded maximum and four bins ordered by run then time. Each bin records populated slots, peak PRBs and 1,200-byte source and UE payload packet counts. Multiply a count by 0.096 for Mbit/s in a 100 ms bin. The table omits pre-request observations, timestamps and packet identifiers. It cannot check the original joins or preconditions on its own.

### Reviewing the 22 December paired results

Run `python3 -IB experiments/wp2_pair_review.py` from the repository root. This offline check verifies the [original manifest and five files](evidence/wp2_paired_20261222/), rescores all 50 positions and compares the [reported counts](evidence/wp2_paired_20261222.json) with the decoded schedule and both holdouts. It checks the original bins at positions 9 and 34 and the slot counts at all restorations. The exact peak comparisons use the table because the frozen rule allows a one-PRB tolerance.

On the original laptop, add `--archive /path/to/original-paired-directory` to check the five original files against the same manifest and compare the CSV byte for byte. The laptop manifest includes the test runtime and timestamp. A fresh execution has a different manifest.

For each run at each position, the UE payload rate over the two consecutive 100 ms bins is the sum of the two packet counts times 0.048 Mbit/s. The script reports the median and largest absolute between-run rate differences for all 50 positions and for the 49 verified in both runs. The second set is a subset of the first. This descriptive comparison cannot identify a cause for delivery differences or estimate a population failure rate.

## January evidence review

Run `python3 -IB experiments/r1_january_review.py` for the public [8 January checkpoint](docs/january-review.md) and `python3 -IB experiments/test_r1_january_review.py -v` for the tests. These use Python and cryptography. The script checks the laptop comparison against the public counts and reruns A1–A3 with fresh synthetic keys. It links each archived decoded quota to the independently reconstructed fixed message and enumerates matching inputs in the published 103-row codec grid. It checks four signed and proposed maximum combinations with the isolated approval predicate and the integrated monitor. Private keys and signatures are discarded.

Compare the output with the [reference](evidence/r1_january_review_20261222.json). Only the [original laptop procedure](docs/experiment-runbook.md#january-scenario-review) checks the five private manifests. Both procedures reuse existing observations. The public replay checks the reported D2 and D3 limitations and cannot establish a new live outcome.

## Archived writer values

The [recorded results](evidence/r1_writer_values_20261222.json) reproduce the printed digest of the four-file laptop manifest. The counts and the request-minus-writer timestamp ranges come from the operator transcript. No raw writer lines are included. All 102 logged maxima matched, including all 21 scheduled restorations at 100%. The 100 WP2 records and two pilot records are reused throughout these checks.

Run `python3 -IB experiments/r1_writer_values.py` to check the [January laptop record](evidence/r1_january_laptop_20261222.json), public report digest and the 21 scheduled restoration positions. Use `python3 -IB experiments/test_r1_writer_values.py -v` to exercise synthetic logs and file replacement checks. The public command reconstructs the manifest from the reported file hashes. It cannot recover private writer lines.

The [original laptop check](docs/experiment-runbook.md#archived-writer-values) verifies all four January files and compares the two archived writer formats with the earlier decoded field report. Neither mode imports a radio writer or invokes Docker. A match establishes consistency across the selected records. The same transactions supplied the field and frame reviews.

### D5 observation start

Run `python3 -IB experiments/r1_d5_review.py` to reconstruct the [timing comparison](evidence/r1_d5_guard_20261222.json). The [derived export](evidence/r1_d5_guard_20261222/) includes the original count table and manifest. All four reconstructed text files match the corresponding manifest entries. The public check compares the reported change with a replay of all 100 rows, independently reassembles the bins and verifies the frozen counts, exact peaks, demand, delivery and sparse positions. The longest verified sequences in runs 1 and 2 are 33 and 34 for the earlier start and 33 and 50 under the frozen rule. The exported counts reproduce both sets of verdicts. The raw captures and DU logs remain private.

On the original laptop run `python3 -IB experiments/r1_d5_review.py --archive "$HOME/Downloads/ric-graded-assurance/evidence/r1-d5-guard-ZkWXNj"`. The read-only check verifies the reported manifest and all five files, compares all 100 rows with the reported outcomes and prints both observation windows for the two affected commands. The expected SHA-256 of `guard.sha256` is `e4fc3fa1277ac1f601c18f46e5116515d95ab1b9bbb94fbcf3c30cbe9df93aac`.

Run `python3 -IB experiments/r1_d5_guard.py` to reconstruct the writer receipt and cross-check group sizes and restoration positions against the published fields. Run `python3 -IB experiments/test_r1_d5_guard.py -v` for synthetic boundary and extraction tests. The earlier WP2 table covers 50–250 ms after ACK. The D5 export adds the first 50 ms and separates the remaining slices.

The [laptop procedure](docs/experiment-runbook.md#d5-observation-start) derives five 50 ms slices for each command. To run the original comparison directly, use `python3 -IB experiments/r1_d5_guard.py --table evidence/r1_d5_guard_20261222/bins.csv`. Only the original archives can corroborate the raw observations. D3 is excluded.

### Observation timing and the next reservation

Run `python3 -IB experiments/wp3_guard_decisions.py` with the same Python and cryptography environment as the public suite. The script reads the [D5 data](evidence/r1_d5_guard_20261222/) checked against the [laptop review](evidence/r1_d5_review_laptop_20261222.json). It runs the existing monitor in 196 temporary SQLite databases and checks the [98 paired rows](evidence/wp3_guard_decisions_20261222.json) byte for byte. The synthetic signing keys are temporary and excluded from the report.

Each row starts with the previous command number. Its successor is the proposed command. The two initial labels use the windows starting at ACK and ACK + 50 ms. The [WP3 summary](evidence/wp3_readback_laptop_20261219.json) identifies all 49 run 1 refreshes as VERIFIED and the only UNKNOWN refresh in run 2 as the one after command 31. This determines all labels without reconstructing any underlying packet counts.

Run `python3 -IB experiments/test_wp3_guard_decisions.py -v` for the regression checks. One changes the later outcome and checks that it cannot influence the preceding decision. The [private comparison](docs/experiment-runbook.md#observation-timing-and-the-next-reservation) additionally reads the previously recorded WP3 bins and decisions. This is a comparison of local reservation logic on the same inputs. It adds no independent radio trials.

The [laptop record](evidence/wp3_guard_decisions_laptop_20261222.json) reports 98/98 refresh rows matched and nine tests passed. Run `python3 -IB experiments/wp3_guard_review.py` with the standard library alone to rebuild the four-entry manifest from the reconstructed entry hashes, check the decision report and reproduce the [figure](docs/wp3-guard-decisions.svg) in memory. Use `--write-figure` to replace the SVG. The check uses the published D5 counts and the single sparse refresh after run 2 command 31. It should find 95 pairs reserved under both starts, two blocked under both and one change. The public files support this arithmetic. The private refresh bins remain on the laptop.

## Bounded model and paper

Run `bash experiments/wp7/reproduce.sh "$(mktemp -d)"` separately with Java, curl and Python 3. It downloads a checksum-pinned TLC jar unless TLA_JAR points to an existing copy. Compare search counts, depth and witnesses as described in the [model notes](docs/wp7-bounded-pilot.md). The full bounded search visited 2,112 distinct states. Its guarantees apply within the model bounds.

To build the paper with a TeX distribution providing IEEEtran, TikZ and the packages listed in the source, run the following from the repository root.

~~~bash
(
  set -e
  out=$(mktemp -d)
  cd manuscript
  for pass in 1 2 3; do
    pdflatex -no-shell-escape -halt-on-error -interaction=nonstopmode -output-directory="$out" A3Gate_IEEEtran_Working_Draft.tex
  done
  echo "$out/A3Gate_IEEEtran_Working_Draft.pdf"
)
~~~

## Evidence boundaries and updates

The [runbook](docs/experiment-runbook.md) distinguishes live collection from offline analysis. Do not run the lab control scripts as part of public reproduction. Anonymised summaries, checksums and synthetic tests support inspection. They cannot establish the origin of a private capture. Raw packets, identifying logs, credentials and private records are excluded. The [progress log](docs/progress.md) records unresolved questions, including D3 coverage at the restart.

For each update, stage the intended public files and regenerate the manifest from a clean working tree with staged changes using the command below. Review the staged diff and rerun the checks. The manifest excludes itself. Cite the resulting commit because anyone able to change the files could also regenerate their checksums.

~~~bash
git ls-files -z -- ':!SHA256SUMS' | LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS
git add SHA256SUMS
~~~
