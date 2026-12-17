# WP1 evidence index

| Date | Evidence | Outcome |
|---|---|---|
| 16 December 2026 | First quota pilot | Peak grants 48 → 10 → 48 PRBs. Both requests had matching ACKs. |
| 16 December 2026 | [G1 aggregate results](g1_results_20261216.json) | Ten cycles. 30 matched ACKs and 30 sustained DU effects. |
| 17 December 2026 | [Aligned R1 benign evidence](r1_benign_20261217.json) | Three matched ACKs and three sustained DU effects, with 100 ms DU and UE traces on the same host clock. |
| 17 December 2026 | [R1 benign variant matrix](r1_benign_matrix_20261217.json) | One trial per directed pair. 20 matched ACKs and 20 sustained DU grant effects. |

The variant matrix JSON records the execution order, frame joins, request-to-ACK timings and the observed DU and UE metrics transcribed from the lab review.

The G1 JSON transcribes the verified lab console review. The R1 JSON holds the three derived source CSVs verbatim, their SHA-256 digests, relative timestamps, per-attempt timings and the four steady-window summaries. The first E2 request provides time zero. The UE series measures UDP payload arrival at the tunnel interface. The [vector figure source](../../manuscript/R1_Benign_Quota_Timeline.tex) renders those bins in the manuscript. The private lab evidence includes the capture, DU and receiver logs, frozen schedule, hash manifests and `g1-attempt-results.csv` with the per-attempt joins. See the [reproduction instructions](../../experiments/wp1/README.md) and the [ACK semantics](../../experiments/wp1/ACK_Semantics.md).

The [legacy inventory](legacy/2026-12-16-lab-inventory.md) records the earlier Milestone 03 and KPM artifacts.
