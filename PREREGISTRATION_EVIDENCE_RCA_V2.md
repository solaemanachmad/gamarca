# Preregistration — EVIDENCE-RCA v2: length-normalized dominant-evidence fusion

## Status and motivation

This is a new, independently preregistered worker run on the same 400 AIOps2025 cases. It does **not** re-rank or re-score the archived v1 outputs. It does not import, execute, or modify GAMA inference.

The v1 audit (`PREREGISTRATION_EVIDENCE_RCA_AUDIT.md`, `reports/evidence_retrieval_audit.md`) completed with 400/400 entity inventory coverage and 0 worker errors, but its fixed equal-vote RRF (`k=60`) ranked the exact ground-truth entity at @1=8/400, @5=16/400, @20=68/400, whereas the metric channel alone reached exact@20=304/400 and topology reached 294/400. The mechanical diagnosis is that with `k=60` and short channel lists (14–58 entities), every reciprocal-rank term falls in a narrow band around `1/61`–`1/120`, so equal-vote RRF becomes "present in many channels" voting and suppresses sharp single-channel evidence.

v2 replaces **only the fusion rule**. Telemetry reading, entity inventory, the four frozen channel rankings, onset handling, and all label-free channel scores remain byte-identical to v1 (`evidence_rca/retrieval.py` is imported unchanged).

## Fixed v2 fusion rule (no fitted parameters)

For each case, let `c ∈ {metric, log, trace, topology}` be the frozen channel rankings produced by `build_candidates(case)`, with `n_c` ranked entities in channel `c`. For an entity `e`:

1. Convert each channel rank `r_c(e)` to a **length-normalized percentile evidence score**
   `p_c(e) = (n_c - r_c(e) + 1) / n_c` if `e` appears in channel `c`, else `0`.
   This makes rank 1 equal to 1.0 and the last rank equal to `1/n_c` in every channel, regardless of channel length or raw score scale.
2. Define three fault-evidence channels (`metric`, `log`, `trace`) and one structural propagation channel (`topology`):
   `ev_max(e) = max(p_metric, p_log, p_trace)`
   `ev_mean(e) = (p_metric + p_log + p_trace) / 3`
3. Fixed score:
   `score(e) = 0.85 * ev_max(e) + 0.05 * ev_mean(e) + 0.10 * p_topology(e)`
   The dominant evidence term keeps a sharp top-ranked signal from being swamped; the mean term gives a small corroboration bonus; topology is a weak structural prior, not an equal vote. These constants are design choices fixed here from the mechanical RRF diagnosis; they are **not** fitted on ground truth, and no alternative weight setting will be compared on ground truth.
4. Evaluate every entity in the v1 `inventory` (so inventory coverage stays 400/400). Deterministic ordering: descending `score`, then descending `p_metric`, descending `p_log`, descending `p_trace`, then ascending entity name. Export the first 100 entities plus the unchanged four channel rankings, aliases, and stats.

No ground-truth field is read by the worker. No threshold, channel weight, or fusion parameter is learned or tuned from labels.

## Evaluation after execution

Only after all 20 v2 archives pass SHA-256, manifest/checkpoint agreement, PIN, case-ID agreement, uniqueness, and zero-error checks:

- Exact and service-family Retrieval@1/3/5/10/20/50/100, using the same `scripts/evidence_retrieval_evaluate.py` and private ground truth as v1.
- Channel ablation (unchanged channels) and v2-vs-v1 fusion comparison on the same 400 cases, with paired McNemar tests on exact/family hit@5 and hit@20.
- Comparison against the V9 candidate ceiling and the v1 metric-only / topology-only channels.

All comparisons are **within-dataset**; no generalization or publication claim is made from these numbers alone. Ground-truth-bearing per-case files remain private; only aggregates are published.

## Decision rule

- If v2 exact@20 exceeds the best single channel (metric, 304/400), deterministic evidence combination adds value over single-channel retrieval; proceed to design an evidence-assessment layer (e.g., LLM adjudication) under a further preregistration.
- If v2 exact@20 does not exceed the best single channel, report v2 as a second negative ablation and prioritize evidence assessment over the verified top-20 candidate pool rather than further rank-fusion variants.

## Execution and verification

20 contiguous shards of 20 cases each, CPU only, five Kaggle accounts with four concurrent jobs per account, /kaggle/working output-only, source extracted to `/kaggle/temp/evidence_rca`, no GitHub cloning inside kernels. Archive prefix `EVIDENCEV2_sXXof20`, manifest `code="evidence-rca-v2"`, `arm="evidence_rca_v2_fusion"`. Verification uses `scripts/verify_evidence_retrieval_artifacts.py` with explicit `--prefix`, `--code`, and `--pin` arguments.
