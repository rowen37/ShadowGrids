# NTL floor-study archive

This folder archives the project's first research design: a nighttime-lights (NTL)
"floor study" that tested whether county outages leave a detectable illumination
layer (satellite pixels that stay bright through deep-outage nights). The study
**failed its pre-registered detection gate (G1)** and the project pivoted to
permit records as the direct measure of backup generation.

Everything here was recovered verbatim from git history (commits `f3d4a83` and
`738f3dd`, before the `ccdab85` restructure removed the NTL pipeline from the
working tree). File names are unchanged.

## Contents

- `frozen_config.json` — all thresholds frozen on 2026-09-22, before any permit
  ("anchor") data was touched: 20-event pool, E3 measurement rules, G1 gate
  definition, sensitivity thresholds.
- `results/` — the failed results themselves:
  - `e3_measurement_summary.csv` — per-event measurement layer (18/20 measurable;
    2 events had no imagery on deep nights).
  - `g1_gate_summary.csv` — per-event observed vs placebo shares at three
    thresholds.
  - `g1_gate_verdict.json` — **verdict: FAIL** (T2 pooled excess p=0.0022 passes;
    T3 event-level Wilcoxon p=0.617, only 6/18 events positive, fails) plus the
    full robustness grid (drop L<=2, drop snow, z*=1.28/1.645/2.33).
  - `stage1_screening.csv`, `stage1_screening_new.csv` — the event-pool screening.
- `SESSION_HANDOFF.md` — the 2026-09 stage plan (E1–E8 chain and gates).
- `模型设定_数学闭合.md`, `模型设定_v1.1_住宅分量增补.md` — the INLA latent-state
  model specification (v1 → v1.2; the v1.2 erratum restricts sign constraints to
  hypothesis parameters only and leaves the floor field θ unconstrained).
- `方法演进说明.md` — method-evolution narrative.
- `literature_review_methods.md` — literature review from the NTL stage.
- `notes/` — working notes, including:
  - `e3_g1_状态核对.md` — the E3/G1 status check (results, robustness,
    discipline notes on what was pre-registered vs post hoc).
  - `inla_input_预览_Laura.md` — Hurricane Laura M0 preview fit
    (θ0 ≈ −0.018, β ≈ +0.349, 0.49% of deep-night pixels above 2× baseline).
  - `e5_collection_plan.md` — anchor-collection plan; under the frozen date rules
    the shared 169-anchor set yielded 0 usable anchors (no date filtering).
- `code/` — the NTL pipeline (GEE export, E3 measurement, G1 gate, INLA input,
  extreme-pixel extraction, report figures).

The narrative summary lives in the progress report (Section 3,
"The nighttime-lights floor study: a negative result").
