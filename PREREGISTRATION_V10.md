# PREREGISTRATION V10 — Replica-family prior pooling (AIOps2025)

Status: frozen before any V10 scored execution. Branch: `v10-replica-family-prior`. Parent: V8/V9 diagnostic arm (`25.12` Final, LA `0.2450`). Ground truth was used only to formulate the structural hypothesis from V9 aggregate diagnostics and to evaluate the frozen arm afterwards; no V10 parameter is fitted to labels.

## Motivation and falsifiable hypothesis

V9 showed that 42 of 302 top-1 errors select the correct service family but the wrong entity level/replica, and that all 42 have a same-family alternative in the exported top-5. A code audit showed pod-specific metric/log/trace/event evidence is already stored on pod entities (the earlier draft hypothesis about collapsed pod evidence was rejected before any run).

The actual structural imbalance is in `Model.prior`: equal prior mass per entity gives a service with `K` replicas `K+1` entity slots in its family (one service plus `K` pods), versus one slot for an independent service or node. For `K=3`, pod replicas collectively receive roughly 75% of the family's prior mass, biasing the marginal posterior toward pod-level answers even when service- or node-level evidence is comparable.

**Hypothesis (label-free, structural):** pooling the prior over replica families — each family (a service together with its pods, or a standalone service/node) receives one equal share, distributed within the family in proportion to the existing hypothesis-weight rule — reduces replica-level bias and improves top-1 localization without adding labels, thresholds, or rerankers.

## Frozen intervention

Active only when `DATASET_PROFILE == "aiops2025"` and `case.memberships` is non-empty:

1. In `gama/core/belief.py::Model.prior`, replace `n_ent = number of distinct entities` with `n_fam = number of distinct replica families`, where `family(e) = members.get(e, e)`.
2. Within each family, raw hypothesis weights remain exactly as before (`bd.RESIDUAL_PRIOR` for residual types, 1.0 otherwise), normalised to the family's single equal share. `h0` prior is unchanged.
3. Calibration, onset tolerance, continuous background, fingerprint roles, A4 membership likelihoods, EM, decision rule, reasoning chain, diagnostic export, and scorer are unchanged.
4. RCA100 path is unchanged: `members` is empty, so the prior formula stays byte-identical.

No post-score threshold, prior weight, or prompt is tuned.

## Gates before execution

- Full pytest suite passes, including RCA100 golden 66/66 and AIOps2025 ontology 6/6.
- New unit test verifies equal family prior mass and unchanged total prior normalisation on synthetic memberships.
- RCA100 golden `_trace` files remain byte-identical.
- Frozen scorer SHA-256 unchanged (`d0ccc357b3f490b4e380370729a259df548e231968b71f4034f6e097dc806c6c`).

## Execution protocol

- 20 contiguous quarter shards, 20 cases each, 400 unique cases, `--fresh`, `--expect-total-cases 400`, CPU only, five Kaggle accounts x four concurrent jobs, no retries or post-score tuning.
- All 20 archives must pass internal SHA-256 sidecars, manifest/checkpoint/CSV/JSONL ID agreement, 400 unique UUIDs, zero errors, and non-empty predictions before scoring.
- Score with the unchanged frozen scorer. Paired comparisons against V8 (primary), V1 baseline, and V7 use two-sided Wilcoxon, 20,000-resample bootstrap CI (seed `20261224`), and Holm correction across the pre-specified comparisons.

## Success criteria (interpretation, not selection)

- **Positive:** V10 Final improves on V8 with paired p < 0.05 after Holm and a compatible LA improvement, with no RCA100 regression.
- **Neutral / negative:** if not significant or if gains and losses offset, report V10 as a frozen ablation and do not tune the prior after scoring.
- Any further step must be separately preregistered; this run does not authorize LLM reranking or held-out work.
