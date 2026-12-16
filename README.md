# A3Gate · IEEE PST 2027 [280]

Research progress and experiment preparation for IEEE PST 2027.

## Status on 16 December 2026

| Work | Status |
|---|---|
| IEEEtran working draft | Migrated and compiled. |
| Experiment plan | Work packages and acceptance evidence mapped. The supervisor tracker covers 48 items. |
| WP1 evidence tooling | Offline summariser passed synthetic checks. The test data validate the tooling. |
| Earlier lab artifacts | August Milestone 03 archive and September KPM capture identified. Contents and checksums await verification. |
| Live WP1 control | Open. An E2 request and ACK have yet to be matched to an independently observed quota change in the evidence reviewed. |

## Next milestone — WP1 / G1, 18 December 2026

1. Read the earlier closure and KPM summaries, verify the available hashes, and identify the deployed component revisions.
2. Check for an existing December control run. If further evidence is needed, run one benign quota change on the lab testbed and match the E2 request and response to independent DU or UE observation.
3. With the observation path established, execute the planned 30-command timing campaign. Record attempted runs, timeouts and missing observations as well as successful matches.
4. Close G1 when the observed quota steps, matched evidence and source-linked ACK semantics are available. Record blockers and remediation separately.

For each future update, add the date, work package, verified outcome, evidence reference and the next action.

## Project files

| File or folder | Contents |
|---|---|
| [Progress log](docs/progress.md) | Verified preparation, evidence gaps, and the next checks |
| [Experiment runbook](docs/experiment-runbook.md) | Work packages, acceptance criteria, and experiment sequence |
| [Supervisor item tracker](docs/supervisor-items.md) | Status of all 48 review and experiment items |
| [WP1 tools and templates](experiments/wp1/) | Manifest, ACK semantics template, CSV schemas, offline summariser, and synthetic checks |
| [WP1 evidence index](evidence/wp1/) | Inventory and review status for earlier lab artifacts |
| [Anonymised IEEEtran working draft](manuscript/A3Gate_IEEEtran_Working_Draft.tex) | LaTeX source for the current working draft |
