# WP1 evidence starter

Use these files in a private research checkout. They are standalone and independent of the xApp and testbed. The two CSVs are header-only. Populate the schedule before the trials and preserve it, then normalise one observation row per attempted command from the raw evidence. Keep trial-level requests and responses separately from window-level grant/throughput data.

```sh
python3 summarise_wp1.py wp1_schedule.csv wp1_observations.csv > wp1_summary.json
```

The summariser requires Python 3.9 or later and reads CSV and nothing from the network. Join each attempt by the unique (run_id, attempt_id) key. A variant identifies a preregistered condition and belongs in the schedule. A row without a send is recorded with response 'not_sent' and empty evidence fields. Other response values are 'ack', 'failure' and 'timeout'. For timeout leave response time/reference blank. For send attempts put a pcap or raw log reference such as a file/frame in request_ref and use a corresponding response reference if applicable.

Use non-negative integer nanoseconds on one already aligned clock per attempt and name the mapping in clock_id. The script does not derive clock alignment. Record the mapping error and observation window convention in the manifest. Record first sustained matching effect time, if any, using one of 'du_grants', 'ue_grants', 'ue_throughput' or 'kpm'. Preserve the source log reference and report any mixed observation type when interpreting latency. The tool reports negative ACK-to-effect offsets, excludes KPM-only observations from independent-effect quantiles, and keeps failures, timeouts and missing scheduled rows visible. Sample quantiles are nearest rank. Exit 1 means scheduled rows are missing, with a JSON summary still emitted. Exit 2 means invalid inputs. The summary is not a verification verdict, an R1 plot generator, a packet parser or proof of scheduler state.

Fill ACK_Semantics.md and run_manifest.json from the recorded evidence. Keep PCAPs and other identifying material in private storage. The supervisor IDs and evidence dependencies are in ../../docs/supervisor-items.md. The runbook and LaTeX source are delivered separately.
