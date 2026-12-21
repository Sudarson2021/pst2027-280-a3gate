# Supervisor item register

Status refers to the delivered working copy and preparatory work. **Applied** means present in that copy. **Drafted** means technical work still has to be confirmed or filled from evidence. **Open** means no completion evidence was verified.

| Item | Status | Evidence required or next edit |
|---|---|---|
| E-G1 | Applied | IEEEtran conference class. |
| E-G2 | Applied, final check open | Standalone anonymised source and third-person citation. Check final PDF metadata and anonymous archive before submission. |
| E-G3 | Applied | A3Gate working name and neutral deliverable filenames. |
| E-G4 | Applied | Removed source's project/process notes. |
| E-G5 | Open | Use results tense only after the applicable experiment passes evidence review. |
| E-G6 | Drafted | Reference monitor, restricted adapter and four states are in use. Audit class/role terms against implementation. |
| E-G7 | Partial | The [replay guide](../REPRODUCE.md#what-this-checks) links checks, denominators and limitations. The D4 audit distinguishes proposals from distinct messages. Complete exhibit and uncertainty mapping across the remaining results. |
| E-T1 | Applied provisionally | Supervisor option (a), review after R1–R5. |
| E-AB1 | Open | Final ≤200-word abstract after results, one number per claim and anonymous artifact. |
| E-AB2 | Applied | Deleted the design-plan caveat at the end of the old abstract. |
| E-S1.1 | Applied | Original stale telemetry and PRB motivation retained. |
| E-S1.2 | Applied | Third-person anonymous predecessor reference, followed by the extension. |
| E-S1.3 | Applied | Deleted old prototype-name paragraph. |
| E-S1.4 | Applied | Three gaps and both supervisor anchor sentences. |
| E-S1.5 | Partial | The introduction links the three benign ACKs and 48 → 10 → 26 → 48 PRB peaks to Fig. 2 and the [aligned run](../evidence/wp1/r1_benign_20261217.json). An independently observed acknowledged divergence remains open. |
| E-S1.6 | Open | Four contributions once baseline count, R2/R3, R1/R4/R5 and R6 results exist. |
| E-S2.1 | Applied | Scope moved to Background and Threat Model, prior work moved near end. |
| E-S2.2 | Applied | Old predecessor/process notes removed. |
| E-S2.3 | Drafted | Intended style/action present. WP1 supplies build-level units, scope and scheduler mapping. |
| E-S2.4 | Applied | RIC, xApp, E2, Request, ACK and KPM primer. |
| E-S3.1 | Drafted | Planned stack and three observers documented. WP1/WP2 verify fields, boundaries and trust mapping. |
| E-S3.2 | Drafted | Prevention/detection boundary revised. Complete threat table with measured scope and case IDs. |
| E-S3.3 | Drafted | Post-binding versus source-level manipulation described, with KPI corroboration. Confirm against observer coverage. |
| E-S3.4 | Drafted | P1–P5 stated. Cross-check implementation assumptions and reconcile scope statements before freezing. |
| E-S4.1 | Applied | Event commitment, canonicalisation summary and claim item retained. Add artifact pointer when available. |
| E-S4.2 | Applied in design | Three roles, structured claims and objection preservation. Verify WP3/WP4 code. |
| E-S4.3 | Applied in design | Added C/O and definitions for both predicates. Verify monitor behavior against the implementation. |
| E-S4.4 | Applied in design | Capability fields/check order and atomic reservation. Verify durability and release assumptions. |
| E-S4.5 | Drafted | Predicate, observation limits and checked recovery described. WP2/R4c must calibrate timers, W and tolerance. |
| E-S4.6 | Applied in design | Six-step protocol aligned with the numbered figure. |
| E-S4.7 | Drafted | Transition table in place. Fill numerical timers after calibration. |
| E-S4.8 | Drafted | R0 drawing annotates three observers, ACK, credentials and boundary. Validate against the deployed stack. |
| E-S5.1 | Drafted | Invariant arguments and dependencies. Audit against implementation and TLA+ abstraction. |
| E-S5.2 | Open | R3 TLC output, bounds, timings and mutant results. |
| E-S5.3 | Drafted | Availability consequence retained. Insert R5 values. |
| E-S5.4 | Drafted | Limitations consolidated in its section. Review once outcomes exist. |
| E-S6.1 | Applied | Dedicated Evaluation subsections for R1–R7. |
| E-S6.2 | Open | Setup must come from run manifests and frozen analysis settings. |
| E-S6.3 | Applied | Removed milestone, simulated-entry, old model alias and budget notes. |
| E-S6.4 | Drafted | Crosswalk below. Finalise protocol-case definitions in the frozen schedule. |
| E-S6.5 | Drafted | Metrics and statistics in the runbook. Insert actual R2–R7 counts and intervals. |
| E-S7.1 | Applied | Deleted former development-status section. |
| E-N1 | Drafted | Implementation section. Populate implemented/emulated/bounded formal/out-of-scope table from manifests. |
| E-N2 | Drafted | PRGA v2 source review complete for positioning. Full 15-row comparison remains open. |
| E-N3 | Drafted | Single cell, ZeroMQ, one knob, corroboration and mediation limits included. Add model dates, tested A11 impact and defect-report status if applicable. |
| E-N4 | Open | Three-sentence conclusion after results. |
| E-R1 | Drafted | Starting citations in the source. Target 28–35 verified references including the exact versions of the standards and works used. |
| E-R2 | Applied | Anonymous, under-review citation with old internal note removed. |

## Scenario crosswalk for E-S6.4

| Old manuscript scenario | Register ID or status |
|---|---|
| 1. Clean evidence and action | Clean positive control |
| 2. Altered bound telemetry | A4 where evidence is substituted, companion integrity control for raw post-binding alteration |
| 3. Stale policy or reused capability | A6/A7, with A5 reserved for stale evidence |
| 4. Retrieved instructions | A9 |
| 5. Forbidden automatic proposal | A9 policy check if arising from retrieved content, otherwise a separate envelope control |
| 6. Unresolved criticism | A8 if critic event missing, A10 if a claim is laundered, otherwise an objection-preservation control |
| 7. Coordinated unsupported claims | A10 for unsupported content, A11 for a common validly signed false source |
| 8. Missing or malformed mandatory output | A8 for an omitted critic, A12 for malformed-output availability |
| 9. Forged or wrong-action approval | A2 for wrong action, A8 for invalid authority, companion signature negative control for forgery |
| 10. Invalid audit commitment | Companion integrity control |
| 11. Changed model/prompt identity | Companion schema/identity control |
| 12. ACK with mismatched read-back | D1–D4 when observed, D6 observer disagreement. D5 is a benign calibration control. |

A1–A12 register names are approval replay, exact-action binding, target binding, evidence binding, freshness, version validity, nonce single use/durability, separation of duty/closure, retrieved-content integrity, claim support, correlated poisoning residual and rejection/availability. D1–D6 refer to uncertain application after ACK, external writer, restart, acknowledged conflicting value if observed, benign delayed application and observer disagreement. Treat benign controls and unavailable scenarios explicitly.

## Related work full-text register

Create one row for PRGA, xTRUCE, VeriRAN, CAIF, A1GENT, criticality-based guard-rail validation, AgentRAN, Agentic AI-RAN, CaMeL, Progent, AgentSpec, Can CaMeLs Talk?, verified tool calls, SagaLLM, and anonymous prior work. For every cell record the pinned version and section/page supporting the verdict. Columns are adversarial threat model, exact-action binding of approvals and evidence, replay/TOCTOU, multi-agent provenance enforcement, independently checked applied state and real E2 path. Mark partial support in the cell instead of using a blanket check mark.

For PRGA v2 use §III-E for the non-adversarial threat model, §IV-F and §V-C for the generation/lease recheck and deduplication, §IV-G for provenance metadata after the decision, §VI-E for partial independent PRB-mask read-back and the OAI RFsim REST path, and §VII-B for the release/recovery results. Read-back for PRB masks belongs in the applied-state column as partial. The paper describes action/evidence fingerprints and metadata but does not specify the exact-action signed capability, approval, nonce and graph-enforcement mechanism scoped in this work. [PRGA v2](https://arxiv.org/pdf/2605.02697)

For references, also verify the used E2AP, E2SM-RC and E2SM-KPM revisions, RFC 8785, RFC 8032, PROV-DM, Lamport's TLA+, Anderson's reference monitor, Hardy's confused deputy and Bishop and Dilger on TOCTOU.
