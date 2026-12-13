# GAMARCA AIOps2025 GAMA Core result

Pinned commit: `d183d093e73ec88d30c91f34a79ab6913a63c471`
Protocol: preregistered GAMA Core, CPU only, no LLM. Four fresh, contiguous, non-overlapping shards of 100 cases each; 400 unique cases in total. No output from `results/invalid_before_fix` was read, merged or scored.

| Metric | Value |
|---|---:|
| n | 400 |
| LA | 0.2425 |
| TA (lower bound) | 0.0925 |
| Exp | 0.1370 |
| Exp (pooled) | 0.1576 |
| Eff | 1.0000 |
| APL | 4.47 |
| Final | 24.77 |
| Exact joint (LA and TA both hit) | 0.0475 |
| n_missing | 0 |

Final 95% case-bootstrap interval: [22.47, 27.18].

Scorer: registered `scripts/aiops2025_score.py` (Cai et al. eq. 1-4; 5,000 resamples, seed 0). Each shard's manifest, per-file SHA-256 sidecar, log, checkpoint and ZIP were verified before merging. Ground truth and the per-case scored table remain private and are not published.
