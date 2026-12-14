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

## Revised execution shape (parallel, output-only workspace)

The earlier 8×50 plan was a safe fallback. The revised plan uses the requested **4×100** shape so
each account finishes its variant in one parallel batch:

- **4 shards × 100 cases** per variant, using `--shard k/4`.
- One account per variant, **four concurrent CPU runs per account** = 20 runs total, all launched
  as one batch. This gives 400 cases per variant with no duplicate or overlapping cases.
- The repo is cloned to **`/kaggle/temp/gamarca`**, outside the output tree. The runner's `--out`
  is **`/kaggle/working`**, so the saved output contains only the run's CSV, JSONL, log, manifest,
  SHA-256 sidecars, checkpoint, and ZIP. No unzip step is needed: loose files and the ZIP are both
  present. The notebook asserts that `/kaggle/working/gamarca` does not exist.
- Every run uses `--fresh`, `--expect-total-cases 400`, dataset `achmadsolaeman/aiops2025`,
  and a unique Kaggle target/output name. No partial output from the cancelled attempt is reused.
- Each notebook verifies 100 unique UUIDs, 100 CSV rows, manifest fresh/error-free, checkpoint
  `n_completed == 100`, and the full artifact set including SHA sidecars and ZIP.

Kaggle community reports allow multiple concurrent CPU commit-mode kernels per account, but the
Pluxa connector exposes only GPU/TPU quota, not a CPU-concurrency counter. The 4-per-account shape
is therefore validated by dry run and, after approval, by checking that all 20 runs register. If
Kaggle rejects any fourth concurrent session, fall back to fewer concurrent runs per account rather
than retrying or bypassing limits.

## Constraints retained

- Frozen `d183d09` baseline, scorer, and preregistrations are unchanged.
- All AIOps2025 Core v2 results remain exploratory; no AIOps2025 label was used for tuning.
- No LLM, GPU, TPU, or paid API. `septiyorini` remains excluded because dataset access was denied.
- New compute submissions still require the Pluxa approval workflow. After approval, submit the
  batch, verify Jobs registration once, and stop without polling.
