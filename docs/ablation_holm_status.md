# Ablation and Holm status (2026-12-15)

## What was completed

- Ran the synthetic leave-one-out suite (`scripts/ablation.py`, 6 scenarios, no data/model):
  full snapshot in `results/rca100/ablation/synthetic_posterior_20261215.csv`.
  This measures the posterior of the chosen entity only. It is **not** RCA100 accuracy and is
  labelled as such everywhere.
- Filled every `\pending` / `\tbd` marker in `paper/*.tex`. No placeholder macros remain.
- Wrote the zero-shot AIOps2025 v1 result and the post-hoc Core v2 appendix into RQ4.
- Documented the same-scorer comparator blocker in RQ4.

## What was NOT completed, and why

Five of the six pre-registered leave-one-module-out runs (M1, M3, M4, M5, M6) have never been
executed on RCA100. Evidence: `results/rca100/ablation/ablation_summary.csv` has empty
`rca100_final` for those rows; no ablation jobs exist among the 92 historical Pluxa runs; no
local RCA100 case data is present on the Windows machine (the Mac is offline). Manufacturing
numbers would be fabrication, so the paper reports "not run" for those cells.

Only M2 has a completed RCA100 result: Final 57.3 vs 62.9, delta -5.6, unadjusted $p=0.009$
(18 better / 5 worse, exact type 14:2).

### Holm correction

The pre-registered family F2 is a Holm correction over the six module comparisons. With only one
completed member, a family-wise adjusted $p$ **cannot be computed**. The paper now states this
explicitly: $p=0.009$ is unadjusted and must not be read as Holm-corrected. To obtain a real
corrected value, five RCA100 ablation runs must be executed and scored with the frozen protocol;
no new experiment was submitted in this session.

## Other honest gaps recorded in the paper

- Evidence→LLM 120B and Belief→LLM 120B were never run; H4 depends on the former and is marked
  "not run" with the reason.
- CRediT roles and the generative-AI declaration are drafted but flagged for corresponding-author
  sign-off; the repository cannot supply verified per-person roles.

## Comparator for AIOps2025 24.77

Published leaderboard Final scores exist (official baseline 39.91; lowest reproduced entrant
48.52; leader 73.95), but they are **not same-scorer**: the challenge uses embedding-cosine TA
and a public `eval.py` whose path term and field weights differ from the challenge slides. Our
registered scorer uses keyword TA lower bound. The paper therefore reports 24.77 as an absolute
pre-registered result and explicitly declines to claim competitiveness or rank. A same-scorer
comparator remains a blocker.
