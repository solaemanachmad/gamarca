# Core v2 evaluation on AIOps2025 (post-hoc, exploratory)

**Status:** evaluation only. No run was repeated, no model or scorer was changed, no new Pluxa
submission was made. Nothing here is an independent zero-shot or held-out confirmation.

## Provenance and integrity

- 20 completed CPU runs at notebook pin `2b47afbcabcc7df2ca0dcbdaa3523568253a84ba`; runner code
  commit in every manifest: `43451b346aaa78c36a1564c1d1b6b3ba217e9086`.
- All 20 `*_all.zip` files and their external `.sha256` sidecars were downloaded through Pluxa.
  Every ZIP hash matched its external sidecar; every file inside every ZIP matched the internal
  SHA-256 sidecar. Manifests are `fresh`, `n_errors = 0`, `shard = k/4`, 100 cases per shard.
- Per variant: 4 × 100 = **400 unique cases**; five variants = **2,000 predictions**. The frozen
  baseline contributes another 400. All six merged answer sets have exactly the same 400 case
  IDs as the official ground-truth file (verified by set equality; no label was used to select
  or tune anything).
- Baseline reproduction check: the frozen scorer returned `Final = 24.76999340936841` for
  `d183d093e73ec88d30c91f34a79ab6913a63c471`, matching the published preregistered result.
- The official ground truth was used **only** by `scripts/aiops2025_score.py`. Per-case scored
  tables and raw answers remain in a private directory and are not part of this repository.

## Headline results

Frozen scorer: Cai et al. eq. (1)–(4), 5,000 case-bootstrap resamples, seed 0. TA is a **keyword
lower bound**; Exp is the mean per-case evidence ratio.

| Arm | LA | TA (lower bound) | Exp | pooled Exp | Eff | APL | Final | 95% CI | Joint LA∧TA |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| v1 baseline (`d183d09`) | 0.2425 | 0.0925 | 0.1370 | 0.1576 | 1.000 | 4.47 | **24.77** | [22.47, 27.18] | 0.0475 |
| adapter_hierarchy | 0.2425 | 0.0925 | 0.1370 | 0.1576 | 1.000 | 4.47 | **24.77** | [22.47, 27.18] | 0.0475 |
| joint | 0.2375 | 0.0950 | 0.1370 | 0.1576 | 1.000 | 4.48 | **24.67** | [22.35, 27.04] | 0.0475 |
| fusion | 0.2400 | 0.0975 | 0.1370 | 0.1576 | 1.000 | 4.46 | **24.87** | [22.57, 27.21] | 0.0475 |
| temporal | 0.2375 | 0.0950 | 0.1370 | 0.1576 | 1.000 | 4.48 | **24.67** | [22.35, 27.04] | 0.0475 |
| integrated | 0.2400 | 0.0975 | 0.1370 | 0.1576 | 1.000 | 4.46 | **24.87** | [22.57, 27.21] | 0.0475 |

**Ranking:** fusion = integrated (24.87) > adapter_hierarchy = v1 (24.77) > joint = temporal
(24.67). The 0.20-point spread is far inside every arm's bootstrap interval.

## Paired comparison against v1

Per-case Final uses the scorer's registered R6 definition; the CI is a paired case bootstrap
(5,000 resamples, seed 0), and p is a two-sided Wilcoxon test.

| Variant | Δ Final vs v1 | Δ 95% CI | p | better / worse / equal | LA gained / lost | TA gained / lost | joint gained / lost |
|---|---:|---:|---:|---:|---:|---:|---:|
| adapter_hierarchy | +0.00 | [0.00, 0.00] | 1.000 | 0 / 0 / 400 | 0 / 0 | 0 / 0 | 0 / 0 |
| joint | −0.10 | [−0.70, 0.60] | 0.642 | 5 / 6 / 389 | 4 / 6 | 2 / 1 | 0 / 0 |
| fusion | +0.10 | [−0.50, 0.70] | 0.803 | 5 / 4 / 391 | 4 / 5 | 2 / 0 | 0 / 0 |
| temporal | −0.10 | [−0.70, 0.60] | 0.642 | 5 / 6 / 389 | 4 / 6 | 2 / 1 | 0 / 0 |
| integrated | +0.10 | [−0.50, 0.70] | 0.803 | 5 / 4 / 391 | 4 / 5 | 2 / 0 | 0 / 0 |

No paired difference is statistically distinguishable from zero. Exact joint LA∧TA hits stayed at
19/400 in every arm; no variant converted a case into a simultaneous localisation + explanation
hit that v1 missed.

## Fault-category view (Final)

| Category | n | v1 | adapter_hierarchy | joint | fusion | temporal | integrated |
|---|---:|---:|---:|---:|---:|---:|---:|
| dns fault | 21 | 23.1 | 23.1 | 23.1 | 23.1 | 23.1 | 23.1 |
| erroneous change | 21 | 1.5 | 1.5 | 1.5 | 1.5 | 1.5 | 1.5 |
| io fault | 28 | 17.3 | 17.3 | 17.3 | 17.3 | 17.3 | 17.3 |
| jvm fault | 55 | 24.2 | 24.2 | 23.5 | 24.2 | 23.5 | 24.2 |
| misconfiguration | 18 | 4.5 | 4.5 | 4.5 | 4.5 | 4.5 | 4.5 |
| network attack | 73 | 36.4 | 36.4 | 35.3 | 35.3 | 35.3 | 35.3 |
| node fault | 82 | 13.2 | 13.2 | 13.7 | 13.7 | 13.7 | 13.7 |
| pod fault | 60 | 18.5 | 18.5 | 17.9 | 18.5 | 17.9 | 18.5 |
| stress test | 42 | 53.7 | 53.7 | 55.6 | 55.6 | 55.6 | 55.6 |

The only consistent category-level movement is `stress test` (+1.9 Final) and `node fault`
(+0.5), offset by `network attack` (−1.1 in the joint/fusion/temporal/integrated arms) and small
losses in `pod fault` / `jvm fault`. Weak categories (`erroneous change`, `misconfiguration`,
`node fault`) remain weak; no Core v2 variant fixes them.

## Entity-level view (Final)

| Level | n | v1 | adapter_hierarchy | joint | fusion | temporal | integrated |
|---|---:|---:|---:|---:|---:|---:|---:|
| node | 82 | 13.2 | 13.2 | 13.7 | 13.7 | 13.7 | 13.7 |
| pod | 123 | 21.4 | 21.4 | 21.0 | 21.4 | 21.0 | 21.4 |
| service | 195 | 31.8 | 31.8 | 31.6 | 31.8 | 31.6 | 31.8 |

Hierarchy normalization was configured for every variant, yet entity-level shifts are at most
0.4 Final points and are confined to the rerank-enabled arms. There is no evidence here that
hierarchy metadata alone improved pod/node localisation.

## What actually changed in the predictions

Byte-level comparison of the merged answer files gives a useful descriptive decomposition:

- `adapter_hierarchy` answers are **byte-identical to v1** (0/400 cases differ). Adding hierarchy
  metadata and diagnostic columns alone did not change any answer.
- `joint` and `temporal` are **byte-identical to each other** (0/400 differ); they differ from
  v1 in 145 cases.
- `fusion` and `integrated` are **byte-identical to each other** (0/400 differ); they differ from
  v1 in 137 cases and from joint/temporal in 10 cases.
- Therefore, on this dataset the observable changes are associated with joint reranking and
  fusion; the temporal flag and the integrated "all-on" configuration produced no additional
  answer changes beyond their respective base arms.

These are associations in one dataset, **not** causal ablation estimates. The configurations are
nested rather than a full factorial, each arm ran as a separate Kaggle session/account, and the
comparison is post-hoc on AIOps2025 after the v1 result was already known. No independent
held-out RCAEval test was run.

## Scorer limitations relevant to interpretation

- **TA is a lower bound**: only keyword substrings in the first 20 words of `reason` count; the
  unspecified embedding fallback is not implemented. A semantically correct explanation can
  score zero.
- **Exp is narrow**: evidence points come from the registered reading of `key_observations` and
  `key_metrics`; only the first 20 characters of each observation are searched. Metric names must
  match as whole tokens. Exp is identical (0.1370) across all six arms here, so it contributes no
  discrimination.
- **Eff is corpus-level and saturated**: it is computed only over LA-correct cases as
  `min(1, exp(-(APL-5)/5))`. All arms have APL ≈ 4.46–4.48 and Eff = 1.0, so the efficiency term
  cannot distinguish them. Per-case Final carries this arm-level constant (scorer R6).
- **LA is exact string match** after whitespace stripping; network attacks accept source or
  destination fields. Near misses are scored as zero.
- **Per-case bootstrap, not repeated runs**: the 95% CI resamples cases from one run per arm; it
  does not capture Kaggle-session variance, prompt/config implementation variance, or dataset
  sampling variance.
- **No official scorer exists in the release**: the frozen script is a documented re-implementation
  with readings R1–R7 fixed before the scored runs; no reading was changed for this evaluation.
- **Joint LA∧TA is rare** (19/400 everywhere), so it has very low power to detect a change.

## Recommendation

1. **Do not adopt Core v2 on the strength of these numbers.** The best observed Final (24.87) is
   0.10 above v1 with a paired CI that crosses zero and p = 0.803; it is within noise.
2. Treat A1 as a clean null control and A4/A5 as showing **no additional answer change** on this
   dataset. A2/A3 produced small, mixed, non-significant shifts: these are hypotheses, not
   confirmed improvements.
3. If follow-up work is warranted, preregister an independent held-out evaluation (the
   RCAEval rule already in `docs/core_v2_exploratory_plan.md`), use a balanced factorial design with
   repeated runs, and target the genuinely weak categories (`erroneous change`,
   `misconfiguration`, `node fault`) rather than further rerank tuning.
4. Keep `d183d09`, the scorer, and all preregistrations frozen. No rerun, model edit, or new
   experiment is justified by this evaluation.

## Blockers / unresolved

- No statistically significant gain; all arm intervals overlap and paired deltas straddle zero.
- No independent held-out confirmation, so v2 remains exploratory post-hoc.
- Eff and Exp are saturated/flat under this scorer, limiting what the Final score can reveal
  about explanation or evidence quality.
- Mac Mini was offline; all retrieval, verification and scoring were done on the Windows
  working PC. Ground truth and per-case tables were kept outside the repository.

## Artifacts

- Safe, publishable: `scripts/verify_core_v2_artifacts.py`, `scripts/evaluate_core_v2.py`,
  `results/aiops2025/core_v2/verification.json`, `results/aiops2025/core_v2/scores.json`,
  `results/aiops2025/core_v2/metrics.csv`, this report.
- Private, not pushed: official `groundtruth.jsonl`, 20 ZIPs, extracted shards, merged answer
  JSONL, per-case scored CSVs.
