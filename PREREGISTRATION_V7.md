# PREREGISTRATION V7 — DRAFT (NOT ACTIVE)

> **Status: DRAFT.** This document becomes binding only after Step 1b (label-free coverage check) fills the Tier A/B/C decision table below and the commit is frozen. Do not run scoring before that.

## 1. Scope and claim

Test whether label-free, CPU-first Bayesian RCA (GAMA) with a **portable dataset adaptation layer** performs well on both RCA100 (103 cases) and AIOps2025 (400 cases), with and without a bounded LLM. No tuning after any score is opened.

## 2. Frozen artifacts (before execution)

| Item | Value |
|---|---|
| Code PIN (ontology + evidence + tests) | `c4e7f9ba29c43c718d18b21ef7f48d6cdd9f0e26` (`gama-core-v2`) |
| AIOps2025 scorer SHA-256 | `d0ccc357b3f490b4e380370729a259df548e231968b71f4034f6e097dc806c6c` (`scripts/aiops2025_score.py`) |
| RCA100 scorer SHA-256 | `952d4931e8ed507f7cf477bba1ec217bb70a950404d85373d36837d5c6c19b0c` (`evaluation/scoring.py`) |
| Golden regression snapshot | `tests/snapshots/gama_golden.json`, 66/66 under `PYTHONHASHSEED=0` |
| Structural ontology tests | `tests/test_aiops2025_ontology.py`, 6/6 offline label-free |
| Environment | `PYTHONHASHSEED=0`, `DATASET_PROFILE` set per subprocess only, `AIOPS_CACHE_FILES` fixed per arm and never changed between compared arms |

## 3. Label-free Step 1b inputs (already obtained / pending)

- `results/aiops2025/aiops2025_structure_audit.txt` — structure audit of `/kaggle/input/aiops2025` (5,889 readable files; `groundtruth.jsonl` explicitly not opened; 410 log, 2,035 metric, 390 trace parquet family files). Confirms no Kubernetes events and that `log-parquet` carries a `message` field.
- **Pending:** `AIOPS_V7_CHECK_obs_coverage.csv` + `PROGRESS.txt` from the label-free 3-case observation coverage check (commit `e5a3629...`, embedded source identical to PIN `c4e7f9b`, zip SHA `c26f835ddb898e1abc3a1aca9a2c0c2a79b04c69688c140b71d372e839853554`).

### Tier A/B/C decision table (to be filled from Step 1b, before scoring)

| Pair | Tier | Discriminative atoms | Step 1b hold count | Final decision |
|---|---|---|---|---|
| `node_network_delay` / `node_network_loss` | A | `node_prop_latency`, `node_prop_error` (≥2 hosted services) | pending | pending |
| `pod_failure` / `pod_kill` | A | `svc_restart_rise`, `ev_restart` | pending | pending |
| `cpu_stress` / `jvm-cpu-stress` | A | `msg_gc`, `log_gc_rise`, `svc_gc_rise` | pending | pending |
| `jvm-latency` / `network_delay` | B | `msg_timeout`, `log_timeout_rise`, `svc_net_drop`, `trace_slow_origin` | pending | pending |
| `jvm-exception` / `erroneous-code` | B | `msg_npe`, `log_npe_rise`, `log_error_rise` | pending | pending |
| `network_loss` / `network_corrupt` | C | declared equivalence class | n/a | collapse; TA ceiling disclosed |

**Rule:** if a Tier A/B pair's discriminative atoms never hold in Step 1b, collapse that pair to a declared Tier C equivalence class (documented TA ceiling). **Do not tune thresholds or invent `con` atoms to force separation.**

## 4. Fixed design decisions

- `phrase()` is **not changed**; its three substring collisions are documented as a TA bias toward over-specific predictions, not exploited.
- Count correction: AIOps2025 has **20** fault types in code (not 18 as in earlier prereg prose), with **17** distinct fingerprint classes at `d1abe19` and **19** after Tier A+B (one deliberate C1 equivalence pair).
- Derived node signals: `DERIVED_MIN_HOSTED = 2` fixed before data inspection; `node_prop_latency` and `node_prop_error` appended only when `PROFILE == "aiops2025"`. RCA100 path is byte-identical.
- Background calibration layer (`α̂_D`, `π̂_D`, `Δ_D`) is label-free and computed per dataset; constants from RCA100 remain frozen for the frozen-transfer arm.

## 5. Arms (single execution per arm, no dev split)

| Arm | RCA100 (103) | AIOps2025 (400) |
|---|---|---|
| `GAMA` frozen (`d1abe19` / `c4e7f9b` core, prior calibration) | already run: Final 62.9, FI 43.7 | already run: Final 24.77 [22.47, 27.18] |
| `GAMA` + V7 Tier A/B/C ontology | new | new |
| `GAMA` + V7 ontology + background calibration | new | new |
| `GAMA` + LLM (Groq `openai/gpt-oss-120b`, reasoning medium, temp 0, seed 0, ZDR) | new (provider reproducibility vs 59.4) | new |
| `EVIDENCE_LLM` (same Groq backbone, LLM-decides reference) | already run (Cerebras); Groq optional | new |

Ground truth is opened **only** by the frozen scorer after all arms finish. No case filtering, no re-scoring under a different metric, no post-hoc constant changes.

## 6. Primary tests and reporting

- Paired Wilcoxon signed-rank + bootstrap 95% CI, **per dataset**, with Holm correction across the declared primary comparisons.
- Ablation ladder: frozen → +ontology → +background calibration, so any gain is attributable.
- Same-scorer comparators: `EVIDENCE_LLM`, `BELIEF_LLM`, `DIRECT_LLM` on RCA100; on AIOps2025, all arms share `scripts/aiops2025_score.py`.
- **No competitiveness claim** against the public AIOps2025 leaderboard (leaderboard TA uses embedding cosine, not the local keyword lower bound).
- If RCA100 drops under the new adaptation layer, report it as-is; per-dataset calibration should prevent it but is not assumed.

## 7. Hash / sign-off checklist

- [ ] Step 1b coverage table filled and Tier A/B/C decisions frozen
- [ ] Final code commit SHA recorded
- [ ] Scorer SHA re-verified at scoring time
- [ ] Corresponding-author sign-off
