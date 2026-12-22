# Reconstruction of the 21 December field report

These are reconstructed copies from the operator's terminal output and the two published schedules. The test times belong to the reported laptop run. The field rows follow deterministically from the schedules and the successful equality checks in [the collector revision](https://github.com/Sudarson2021/pst2027-280-a3gate/blob/7d38bb60f10d112dd7a984fdd4573c375b8f8633/experiments/r1_control_fields.py). All four file digests together reproduce the reported SHA-256 of the manifest.

Run `sha256sum -c fields.sha256` from this directory. The [record](../r1_control_fields_20261221.json) contains the manifest digest. File agreement establishes consistency with the transcript. Independent packet decoding requires the original captures.

The first two groups are the WP2 holdouts. The last group covers the earlier D3 pilot's cap and restoration requests. Their shared F1AP ID does not establish UE identity across the restart.
