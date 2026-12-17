# WP1 evidence starter

Use these files in a private research checkout. They are standalone and independent of the xApp and testbed. The two CSVs are header-only. Populate the schedule before the trials and preserve it, then normalise one observation row per attempted command from the raw evidence. Keep trial-level requests and responses separately from window-level grant/throughput data.

```sh
python3 summarise_wp1.py wp1_schedule.csv wp1_observations.csv > wp1_summary.json
```

The summariser requires Python 3.9 or later and reads CSV and nothing from the network. Join each attempt by the unique (run_id, attempt_id) key. A variant identifies a preregistered condition and belongs in the schedule. A row without a send is recorded with response 'not_sent' and empty evidence fields. Other response values are 'ack', 'failure' and 'timeout'. For timeout leave response time/reference blank. For send attempts put a pcap or raw log reference such as a file/frame in request_ref and use a corresponding response reference if applicable.

Use non-negative integer nanoseconds on one already aligned clock per attempt and name the mapping in clock_id. The script does not derive clock alignment. Record the mapping error and observation window convention in the manifest. Record first sustained matching effect time, if any, using one of 'du_grants', 'ue_grants', 'ue_throughput' or 'kpm'. Preserve the source log reference and report any mixed observation type when interpreting latency. The tool reports negative ACK-to-effect offsets, excludes KPM-only observations from independent-effect quantiles, and keeps failures, timeouts and missing scheduled rows visible. Sample quantiles are nearest rank. Exit 1 means scheduled rows are missing, with a JSON summary still emitted. Exit 2 means invalid inputs. The summary is not a verification verdict, an R1 plot generator, a packet parser or proof of scheduler state.

Fill ACK_Semantics.md and run_manifest.json from the recorded evidence. Keep PCAPs and other identifying material in private storage. The supervisor IDs and evidence dependencies are in ../../docs/supervisor-items.md. The runbook and LaTeX source are delivered separately.

## Reproduce the G1 campaign review

Use Python 3.9 or later. From the repository root, pass the private lab directory containing `schedule.csv`, `first-pilot-endpoints.tsv`, `e2-control-endpoints.tsv`, and `du.log`. Set the locally recorded scheduler UE index and C-RNTI. The output path should be new.

```sh
python3 experiments/wp1/review_g1.py "$RUN_DIR" \
  --ue-index "$UE_INDEX" --rnti "$C_RNTI" \
  --output "$RUN_DIR/g1-attempt-results-reproduced.csv"
```

The reviewer retains every planned attempt, matches the single recorded SCTP association using endpoints and per-direction tags, and checks the prior and steady peaks. It records first supporting grant and confirmation timestamps in nanoseconds. The tested G1 settings are 20%, 50% and 100% on the 52-PRB carrier. The wire requestor sequence begins at 1 and follows the frozen attempt IDs. A later run with a different association needs its own reference endpoint export.

## Prepare the R1 time series

Use the timestamped CSV produced by `review_g1.py` with the same UE selector. The exporter writes the maximum new DL grant in each 100 ms bin, the E2 request/ACK and observer markers, and the native UE receiver intervals.

```sh
python3 experiments/wp1/export_r1_series.py "$RUN_DIR" \
  "$RUN_DIR/g1-attempt-results-reproduced.csv" "$RUN_DIR/r1-series" \
  --ue-index "$UE_INDEX" --rnti "$C_RNTI"
```

DU bins and control markers share the first E2 request as time zero. UE throughput uses the receiver's native interval clock. The aligned UE columns stay blank until both `--ue-zero-offset-s` and `--ue-alignment-uncertainty-ms` are supplied from an independently measured alignment. Set the offset to the receiver interval origin minus the first E2 request time, in seconds. Empty DU bins carry a zero grant count and an empty peak. These files can support the benign portion of R1. The control-variant and divergence evaluations require their own evidence.

The [17 December benign R1 evidence](../../evidence/wp1/r1_benign_20261217.json) contains the three derived CSV streams and their hashes. For that run, the plotted UE series comes from UDP payload arrivals at the UE tunnel on the same host packet clock as E2. The separate iperf3 interval series keeps its native time basis. The [manuscript vector](../../manuscript/R1_Benign_Quota_Timeline.tex) renders the aligned data.
