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

## Next checkpoint

Obtain an acknowledged divergence with qualified observer evidence. Record clean rejection and insufficient observation as distinct outcomes. Run the [read-only coverage audit](../experiments/audit_wp2.py) on the private freeze directory. Preserve this result and record any replication as a separate run. G2 remains open.
