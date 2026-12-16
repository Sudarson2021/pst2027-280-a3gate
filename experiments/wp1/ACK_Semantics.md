# WP1 ACK semantics record

**Status:** awaiting lab evidence  
**Date, run ID, bench and config hash:**  
**Code and container identities:**  
**Protocol revisions and advertised RC RAN function:**  

| Path | Deployed file and function | Evidence or observation |
|---|---|---|
| xApp encoder and target binding | | Style, action, scope identifiers |
| Actual OCUDU decoder and RC handler | | Units, accepted bounds, min/max/dedicated support |
| Scheduler mapping and rounding | | Per-UE or per-slice effect, denominator, rounding and observable cap |
| DU callback / scheduler first consumes change | | Where the application takes effect |
| E2 ACK/Failure emitted | | Return condition and relative order in code |
| DU, UE and KPM observer inventory | | Actual fields, sample resolution, clock and caveats |

**Benign sequence:** Record offered rate, receiver rate/loss, effective cap and each Request/ACK or Failure frame.  
**30-command campaign:** Record the denominator before running, response counts, matched independent effects, missing effects, nearest-rank time quantiles and timing uncertainty.  
**Artifact paths and SHA-256:** Record pcap, traffic logs, DU/UE/KPM logs, config, frozen schedule, normalized observations and summary.  
**G1 decision:** Record whether quota steps reproduce and whether source and timing evidence support the ACK interpretation. Record blockers, their first observed dates and the next gate.
