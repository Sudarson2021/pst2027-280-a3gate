# WP2 observation timing export

The operator supplied the original `bins.csv` and `guard.sha256` from the 22 December laptop run at `e08f8aa`. The other four listed files are reconstructions. The terminal transcript provides the environment, test names and duration, and printed summary. Running the table replay reproduces `replay.txt`. All five files match the operator's manifest. The [result record](../r1_d5_guard_20261222.json) pins its digest. These checks establish byte agreement. Raw traffic and DU logs remain on the laptop.

Each of 100 rows identifies the run, command number, previous maximum and scheduled maximum in percent. Five groups of four counts start at 0, 50, 100, 150 and 200 ms from ACK. Each covers 50 ms including the left edge and excluding the right. Each records populated new downlink slots, peak PRBs, source packets and UE packets. A packet carries 1,200 bytes of UDP payload. Run 1 and run 2 are separate sequences. No D3 command enters the table.

For each 100 ms bin add the two slot counts and packet counts separately and take the larger of the two peaks. Compare slices 1+2 and 3+4 with slices 2+3 and 4+5. The latter reconstruct the [frozen bins](../wp2_paired_20261222/paired.csv). All 200 peaks at each start equal their references. All bins meet the demand and delivery checks. Coverage alone accounts for the following exceptions.

| Run and attempt | Slots per consecutive 50 ms slice | At ACK | After 50 ms | Peak in every assembled bin |
|---|---|---|---|---|
| 1, 34 | 18, 29, 19, 29, 26 | 47, 48 · UNKNOWN | 48, 55 · UNKNOWN | 48 PRBs |
| 2, 16 | 39, 46, 19, 13, 48 | 85, 32 · UNKNOWN | 65, 61 · VERIFIED | 39 PRBs |

For run 2 command 16, 19 + 13 gives only 32 slots in [100,200) ms. Moving the boundaries splits these two sparse slices across the two bins. Each then exceeds the 50-slot minimum. The checks share 150 ms of evidence per command. They cannot establish the time of application.

From the repository root run `python3 -IB experiments/r1_d5_review.py`. See the [reproduction guide](../../REPRODUCE.md#d5-observation-start) for the separate private archive check.
