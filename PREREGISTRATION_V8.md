# PREREGISTRATION V8 — FROZEN (ACTIVE; no V8 score opened)

> **Status: FROZEN.** Author sign-off 2026-12-23; code PIN and payload SHA recorded below; no V8 score has been opened. V7 (`408698f`, prereg `e94094b`) and its scored result (`25.41 [23.13, 27.77]`, `reports/v7_onto_evaluation.md`) are frozen and unchanged.

| Frozen artifact | Value |
|---|---|
| V8 code PIN | `f3b45a10dfe1cbf6aeaa716a5495eb185c37dc34` (`v8-cal-batch`) |
| V8 shard notebooks branch | `v8-cal-batch` @ `f80565345285756fe59c323abc7c6b359c497d63` (`notebooks/v8_run/V8CAL_s00.ipynb` … `s19.ipynb`) |
| Embedded source payload | `results/aiops2025/v8_run_payload.zip`, SHA-256 `2208126a91ed2a491c28597eb5e3f5a316232ae184aca718121f5ff705d1d170` |
| `DELTA_D_S` | `60.0` s (from `apm/service` 60-s cadence in `results/aiops2025/aiops2025_structure_audit.txt`; formal label-free `STEP_V8_0.json` job `run_ee7f59ea-c362-4dd7-a840-76c8b7bf7a46` runs in parallel and will be attached before scoring) |
| `ONSET_TOL(D)` | `3 · 60.0 = 180.0` s (AIOps2025 only; RCA100 stays `60.0` s) |
| Scorer SHA-256 | `d0ccc357b3f490b4e380370729a259df548e231968b71f4034f6e097dc806c6c` (AIOps2025), `952d4931e8ed507f7cf477bba1ec217bb70a950404d85373d36837d5c6c19b0c` (RCA100) |
| Gate | `pytest -q` 15/15, AIOps2025 structural ontology 6/6, RCA100 golden `tests/snapshots/gama_golden.json` 66/66 under `PYTHONHASHSEED=0` |

## 1. Scope and claim

Test whether **label-free, dataset-native calibration of two RCA100-era constants** improves root-entity localisation on AIOps2025, while leaving the Bayesian engine, ontology, fingerprints, and scorer untouched.

V7 established that the ontology ceiling is not the dominant bottleneck at TA ≈ 0.09–0.11: five ontology variants and the V7 refinement all landed in `24.67–25.41`. The largest remaining error is root-entity localisation (V7 LA = 0.2400; `node fault` 0.061, `pod fault` 0.033). Two constants inside the belief model are still fixed to RCA100's telemetry regime:

| Constant | Current value | Where | Why it is dataset-dependent |
|---|---|---|---|
| `ONSET_TOL` | `60.0` s | `gama/core/belief.py:34`, `onset_loglik()` | Temporal-precedence tolerance in seconds; tied to the sampling cadence of the benchmark |
| `ALPHA` (continuous signals) | `0.05` | `pipeline/calibration/belief.py:30`, used by `Model.p_holds()` | False-alarm / background rate of continuous tests; categorical signals already use per-case background `bg` |

This is **not score-driven tuning**: V7's outcome selected *which capability to test* (entity localisation), not any numeric threshold. Both V8 rules below are fixed by formula from label-free properties of the dataset's own telemetry before any V8 score is opened.

## 2. Fixed rules (label-free, frozen before scoring)

Let `D` be the dataset and `a` a continuous signal.

1. **Dataset-native onset tolerance.** Compute `Δ_D` = median positive spacing between consecutive timestamps within each `object_id` series of `D`'s `metric-parquet/apm/service/*.parquet` files, reading only the `time` and `object_id` columns. Fix `c = 3` a priori and set
   `ONSET_TOL(D) = c · Δ_D`, stored as `data.dataset_profile.DELTA_D_S` and applied only in `onset_loglik()` when `PROFILE == "aiops2025"`.
   *Precondition (label-free Step V8-0):* if `Δ_D` cannot be estimated from the release, declare V8-0 failed and do not run V8; do not fall back to a value chosen after seeing a score.
2. **Dataset-native continuous background.** For each case, estimate the false-alarm rate of continuous signal `a` from the case's own baseline pseudo-windows, using the same empirical conformal test already in `pipeline/calibration/fault.calibrate()`: for each `kind_pool` null `N` (the `db["_null"]` pseudo-window scores), score every `z ∈ N` by `p(z) = (1 + #{x ∈ N : x ≥ z}) / (|N| + 1)` and count `k = #{z ∈ N : p(z) ≤ α_0}` out of `n = |N|`. Shrink toward `α_0 = 0.05` with `w = 10` pseudo-observations (matching `BG_PRIOR_WEIGHT`) and clamp to `[0.01, 0.25]`:
   `α̂_{D,a} = (k_a + w·α_0) / (n_a + w)`.
   Replace `base = bd.ALPHA` for `o["kind"] == "cont"` in `Model.p_holds()` with `base = α̂_{D,a}` (looked up by `(a, is_node)` via the signal's `kind_pool`, default `α_0`) **only** when `PROFILE == "aiops2025"`. `bd.ALPHA` in `observations()`, onset detection, and `first_movers()` is unchanged.
3. **Strict isolation.** All V8 changes are gated by `DATASET_PROFILE == "aiops2025"`. The RCA100 code path is byte-identical to `408698f` and remains the golden regression gate (66/66 under `PYTHONHASHSEED=0`).
4. **Unchanged.** `THETA_K=0.8`, `THETA_U=0.6`, `THETA_P=0.6`, `ALPHA_C=0.05`, `H0_PRIOR=0.1`, `RESIDUAL_PRIOR=0.5`, `THETA_T=0.9`, `PI_MIN/MAX`, `EM_ITERS`, `BG_PRIOR_WEIGHT=10`, all fingerprints/Tier C declarations, `phrase()`, `decide()`, and scorer SHA `d0ccc357b3f490b4e380370729a259df548e231968b71f4034f6e097dc806c6c`.

## 3. Preregistered arms and tests

| Arm | Definition | Status |
|---|---|---|
| `v1_baseline` | frozen zero-shot `d183d09` | scored: 24.77 [22.47, 27.18] |
| `v7_onto` | frozen V7 ontology `408698f` | scored: 25.41 [23.13, 27.77] |
| `v8_cal` | V7 + rules 1–2 above | **not yet run** |

- Primary comparison: `v8_cal - v7_onto` on per-case Final (R6), two-sided Wilcoxon + 5,000-resample case bootstrap (seed 0).
- Secondary comparisons: `v8_cal - v1_baseline`, plus LA / TA / Exp / APL reported separately to show whether any gain comes from entity localisation rather than type scoring.
- Multiplicity: Holm correction across the two V8 contrasts; report both unadjusted and adjusted p.
- If V8 improves LA but not TA, report that explicitly rather than claiming a general transfer gain.

## 4. Ground-truth discipline

Ground truth is opened **only** by the frozen scorer after all V8 shards finish. Step V8-0 reads timestamp metadata and observation windows only; no `groundtruth.jsonl`, no diagnosis, no score. No atom, role, or constant may be changed after the V8 score is opened. Golden regression is a reproducibility gate, not a development signal.

## 5. Execution plan (matches V7)

20 CPU Kaggle shards (`V8CAL_s00`–`s19`, 20 cases each), 5 accounts × 4 concurrent, `mode=create`, self-contained base64 payload extracted to `/kaggle/temp/gamarca`, `/kaggle/working` output-only, dataset `achmadsolaeman/aiops2025`, `--fresh --expect-total-cases 400`. `septiyorini` remains excluded (dataset access denied). No polling after registration.

## 6. Sign-off checklist

- [x] Step V8-0 label-free `Δ_D` corroborated by structure audit (60 s); formal `STEP_V8_0.json` job in parallel, attached before scoring
- [x] Rules 1–2 implemented and gated (`PROFILE == "aiops2025"`); RCA100 path byte-identical; golden 66/66 verified
- [x] Structural ontology tests 6/6 and full `pytest -q` 15/15
- [x] Final V8 code commit SHA recorded here (`f3b45a10…`)
- [x] Scorer SHA re-verified (`d0ccc357…`)
- [x] Author sign-off before any V8 execution
- [ ] **Freeze rule:** no atom, role, or constant changes after the V8 score is opened
