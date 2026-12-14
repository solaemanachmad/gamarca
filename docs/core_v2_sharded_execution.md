# Core v2 sharded execution: timeout diagnosis and corrected plan

## What happened to the five runs submitted on 2026-12-13

All five Core v2 runs were submitted at `2026-12-13T15:47Z` and ended as **cancelled** at
`2026-12-14T03:47Z–03:48Z`, i.e. after the Kaggle 12-hour notebook limit. This is not a model,
scorer, or code failure: `error` is `null` and `cancel_requested` is `false` on all five runs.

The notebooks attempted **all 400 cases in one run**. The runner writes CSV/JSONL/checkpoint
incrementally, so partial files exist, but the notebook verification cell never ran and no
`<name>.manifest.json` or `.sha256` sidecars were produced. Those partial outputs are therefore
**incomplete and must not be merged, scored, or reused**.

| Variant | Completed cases at timeout |
|---|---:|
| adapter_hierarchy | 113 / 400 |
| joint | 127 / 400 |
| fusion | 126 / 400 |
| temporal | 119 / 400 |
| integrated | 116 / 400 |

Timing from the integrated partial CSV (`n=116`):

- mean `wall_s` 370.7, median 362.6, max 690.7
- mean `load_time_s` 358.0 (about 97% of wall time)
- mean `pipeline_time_s` 12.3

The bottleneck is case loading, not the Core v2 reasoning. At roughly 6.2 minutes/case, 400 cases
need about 41 hours, which cannot fit in a 12-hour Kaggle session.

## Corrected execution shape

Use the same proven sharding pattern as the frozen baseline, but finer to leave headroom:

- **8 shards × 50 cases** per variant, using `--shard k/8`.
- 5 variants × 8 shards = **40 runs**, all CPU-only.
- One run per authorized account at a time. With five accounts, execute in **8 sequential waves**;
  each wave submits one shard of each variant.
- Every run uses `--fresh`, `--expect-total-cases 400`, dataset `achmadsolaeman/aiops2025`,
  and a unique Kaggle target/output name. No partial output is reused.
- Each notebook verifies 50 unique UUIDs, 50 CSV rows, manifest fresh/error-free, checkpoint
  `n_completed == 50`, and the full artifact set including SHA sidecars and ZIP.

## Constraints retained

- Frozen `d183d09` baseline, scorer, and preregistrations are unchanged.
- All AIOps2025 Core v2 results remain exploratory; no AIOps2025 label was used for tuning.
- No LLM, GPU, TPU, or paid API. `septiyorini` remains excluded because dataset access was denied.
- New compute submissions still require the Pluxa approval workflow. After approval, submit one
  wave, verify Jobs registration once, and stop without polling.
