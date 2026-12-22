# WP2 paired effects, 22 December 2026

The operator supplied the original [derived table](paired.csv) and [manifest](paired.sha256) for the [paired replay](https://github.com/Sudarson2021/pst2027-280-a3gate/blob/d89ffcfe1200fa30c0d862358d297235e8d0f3a8/experiments/review_r1_paired_effects.sh). The manifest matches the digest in the terminal report. We reconstructed the four text files from that transcript and the output of the table checker. Every text file matches its original SHA-256 entry. The timestamp and test runtime refer to the laptop execution.

Run `sha256sum -c paired.sha256` from this directory. From the repository root, run `python3 -IB experiments/wp2_pair_review.py` to verify the manifest and all five entries, rescore the bins and reproduce the [delivery statistics](../wp2_paired_20261222.json). See the [reproduction instructions](../../REPRODUCE.md#reviewing-the-22-december-paired-results) for units and scope.

The 50 positions align the two WP2 schedules. Neither the D3 pilot nor the later overlapping persistence windows contribute to these counts. The packet captures and lab logs remain private.
