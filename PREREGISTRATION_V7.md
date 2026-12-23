# PREREGISTRATION V7 — FROZEN

> **Status: FROZEN (author approved execution on 2026-12-23).** Step 1b (label-free coverage check) has filled the Tier A/B/C decision table below. No AIOps2025 score, diagnosis, or ground truth has been opened at the time of freeze. **No atom, role, or constant changes after scoring is opened.**

## 1. Scope and claim

Test whether label-free, CPU-first Bayesian RCA (GAMA) with a **portable dataset adaptation layer** performs well on both RCA100 (103 cases) and AIOps2025 (400 cases), with and without a bounded LLM. No tuning after any score is opened.

## 2. Frozen artifacts (before execution)

| Item | Value |
|---|---|
| Base code PIN (ontology + evidence + tests) | `c4e7f9ba29c43c718d18b21ef7f48d6cdd9f0e26` (`gama-core-v2`); Step 1b source zip SHA `c26f835ddb898e1abc3a1aca9a2c0c2a79b04c69688c140b71d372e839853554` |
| Final V7 code commit SHA | `408698fb98f6ae12a644c05794b438bc1e78254b` (base `5ed3ccc9f466b1a9b4f23fe6f023530d11a44bc8`; `gama/core/evidence.py` reverted to `d1abe19`, so core engine is unchanged) |
| AIOps2025 scorer SHA-256 | `d0ccc357b3f490b4e380370729a259df548e231968b71f4034f6e097dc806c6c` (`scripts/aiops2025_score.py`) |
| RCA100 scorer SHA-256 | `952d4931e8ed507f7cf477bba1ec217bb70a950404d85373d36837d5c6c19b0c` (`evaluation/scoring.py`) |
| Golden regression snapshot | `tests/snapshots/gama_golden.json`, 66/66 under `PYTHONHASHSEED=0` (full `pytest -q`: 15/15) |
| Structural ontology tests | `tests/test_aiops2025_ontology.py`, 6/6 offline label-free |
| Environment | `PYTHONHASHSEED=0`, `DATASET_PROFILE` set per subprocess only, `AIOPS_CACHE_FILES` fixed per arm and never changed between compared arms |

## 3. Label-free Step 1b inputs (obtained)

- `results/aiops2025/aiops2025_structure_audit.txt` — structure audit of `/kaggle/input/aiops2025` (5,889 readable files; `groundtruth.jsonl` explicitly not opened; 410 log, 2,035 metric, 390 trace parquet family files). Confirms no Kubernetes events and that `log-parquet` carries a `message` field.
- `results/aiops2025/v7_check/AIOPS_V7_CHECK_obs_coverage.csv` (SHA `49d669ae24fd71fad5a5dd507cde5a23165e9348fac2220e4015bf610cf5eed4`) + `PROGRESS.txt` (SHA `3f1984b671e3ade54c3082461f11bcfe74e27182410846f48cdaef5cc30ebd55`) + `AIOPS_V7_CHECK_all.zip` (SHA `5ed8508a68ccea948019ac58aaa8463f5464535e2c23eefae7001739a08b8641`) — 30 chronologically first cases, sorted by `(start, uuid)`, label-free: `groundtruth.jsonl` never opened, no diagnosis, no score. Kaggle run `run_f2274204-867b-469f-a471-f267c3c4ccc2`, revision `5ed3ccc9f466b1a9b4f23fe6f023530d11a44bc8`, completed `2026-12-22T10:11:53Z`, dataset `achmadsolaeman/aiops2025`, `https://www.kaggle.com/code/achmadsolaeman/v7-ontology-check?scriptVersionId=17`. `cases` = distinct case UUIDs where the signal holds; `pairs` = holding (case, entity) instances.

### Tier A/B/C decision table (filled from Step 1b, before scoring)

| Pair | Tier | Discriminative atoms | Step 1b hold count (cases / pairs) | Final decision |
|---|---|---|---|---|
| `node_network_delay` / `node_network_loss` | A → **C** | `node_prop_latency`, `node_prop_error` (≥2 hosted services) | `node_prop_latency` 10/18; `node_prop_error` **0/0** | **Collapse** to Tier C; derived node signals removed from ontology and evidence |
| `pod_failure` / `pod_kill` | A → **C** | `svc_restart_rise`, `ev_restart` | **0/0**; **0/0** | **Collapse** to Tier C; no restart `sup` or `con` fabricated |
| `cpu_stress` / `jvm-cpu-stress` | A → **C** | `msg_gc`, `log_gc_rise`, `svc_gc_rise` | **0/0**; **0/0**; **0/0** | **Collapse** to Tier C; GC atoms removed from `jvm-cpu-stress` |
| `jvm-latency` / `network_delay` | **B** | `msg_timeout`, `svc_net_drop`, `log_timeout_rise`, `trace_slow_origin` (shared) | `msg_timeout` **7/21**, `svc_net_drop` **18/96**, `log_timeout_rise` 0/0, `trace_slow_origin` 21/21 | **Keep** B1 conservative `sup` asymmetry, using only the two observed atoms; no `con` added |
| `jvm-exception` / `erroneous-code` | B → **C** | `msg_npe`, `log_npe_rise`, `log_error_rise` | **0/0**; **0/0**; **0/0** | **Collapse** to Tier C; revert to base `d1abe19` fingerprints |
| `network_loss` / `network_corrupt` | **C** | declared equivalence class | n/a | **Collapse** (unchanged); TA ceiling disclosed |

**Rule applied:** if a Tier A/B pair's discriminative atoms never hold in Step 1b, collapse that pair to a declared Tier C equivalence class (documented TA ceiling). **No threshold was tuned and no `con` atom was invented to force separation.** Only B1 survived observability verification.

### TA ceiling disclosure (consequence of the 5 Tier C classes)

- AIOps2025 has **20** fault types; after Step 1b there are **15 distinct fingerprint classes** (5 declared Tier C pairs, including the pre-existing `network_loss`/`network_corrupt`).
- On the full-vector `decide()` reachability probe, **14/20** types are reachable: 4 Tier C partners resolve deterministically to their first member, and `pod_failure`/`pod_kill` are additionally shadowed by `target_port_misconfig` — a pre-existing property of base `d1abe19` (identical 4 key+sup signals, fewer `con`/`may` atoms), not introduced by V7.
- Therefore at most 15 distinct labels can ever be predicted, and for the 10 types in declared Tier C classes perfect Type Accuracy is impossible by construction. This ceiling is reported with every AIOps2025 result; no post-hoc label remapping is allowed.

## 4. Fixed design decisions

- `phrase()` is **not changed**; its three substring collisions are documented as a TA bias toward over-specific predictions, not exploited.
- Count correction: AIOps2025 has **20** fault types in code (not 18 as in earlier prereg prose), with **17** distinct fingerprint classes at `d1abe19`, **15** after Step 1b Tier C collapses.
- Derived node signals (`DERIVED_MIN_HOSTED = 2`, `node_prop_latency`, `node_prop_error`) were designed before data inspection; Step 1b showed `node_prop_error` never holds, so A1 collapsed to Tier C and both the derivation and the `gama/core/evidence.py` gate were removed. The RCA100 path remains byte-identical to `d1abe19`.
- The sole ontology change relative to `d1abe19` is B1: `network_delay.sup` = `["trace_slow_origin", "msg_timeout", "svc_net_drop"]` (all observed in Step 1b; `log_timeout_rise` dropped as unobserved).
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

- [x] Step 1b coverage table filled and Tier A/B/C decisions specified (5 Tier C classes, 1 Tier B pair)
- [x] Final code commit SHA recorded (see §2)
- [ ] Scorer SHA re-verified at scoring time
- [x] Corresponding-author sign-off (execution approved 2026-12-23)
- [x] **Freeze rule:** no atom, role, or constant changes after scoring is opened
