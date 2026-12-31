# Preregistration — RGCE-v3: Reliability-Gated Causal Evidence RCA (RCA100 + AIOps2025)

Written 2026-12-31, **before** any v3 code is executed or any v3 output is produced.
This is a new, independent worker run. It does **not** import, execute, or modify GAMA inference, and it does **not** re-rank or re-score the archived v1/v2 outputs.

## 1. Why this model (mechanistic motivation from completed, verified ablations)

Verified results on AIOps2025 (400 cases):
- Entity inventory coverage is 400/400 in v1 and v2 → entity resolution is solved.
- v1 equal-vote RRF (`k=60`) exact@20 = 68/400; v2 length-normalized dominant-evidence fusion exact@20 = 290/400 (paired McNemar p < 1e-15 vs v1), but **below** the best single channel (metric-only 304/400). Therefore **fixed-weight rank fusion is not the right abstraction**.
- Channel roles differ by fault physics: topology channel alone reaches **82/82** exact@20 on node faults and 294/400 overall; metric channel reaches **27/28** on io faults and 304/400 overall; log/trace give family-level evidence (log exact@20 = 45 but family@20 = 211; trace 23 → 164).
- v1 `_topology_channel` traverses the topology **undirected** and explicitly excludes the leader itself (`target != source`), so an entity that is itself the strongest anomaly source is never credited by propagation.

RGCE-v3 therefore replaces rank fusion with a **reliability-gated, causally constrained scoring model**:
1. Decide *which modality is trustworthy in this case* from telemetry quality alone (label-free gate), rather than blending all modalities with fixed weights.
2. When direct metric evidence is strong, keep it as the anchor and **re-rank only within the metric-anchored pool** using directed propagation consistency and causal onset precedence (multiplicative gating, so a zero-metric entity cannot be promoted by popularity).
3. When direct metric evidence is weak, switch to a **directed topology propagation** arm (rescuing node/service faults where metric evidence is absent).
4. Emit a deterministic, evidence-cited explanation from the same telemetry (no LLM, no labels).

## 2. Frozen inputs and dataset independence

- `evidence_rca/retrieval.py::build_candidates(case)` is imported **unchanged** (frozen v1 telemetry adapter, four channel rankings, inventory, stats). No dataset-specific branch: both `Case` (RCA100) and `AIOpsCase` (AIOps2025) expose `.case_id`, `.alert.alert_timestamp`, `.observations`, `.topology` (`networkx.DiGraph`).
- `service_family(name)` is used only as a generic suffix-normalization helper; on RCA100 UUID entity IDs it is identity, so the model degrades gracefully without a family hierarchy.
- No ground-truth field, posterior, ontology score, or fit parameter is read by the worker. No learned model, no embedding, no GPU.

## 3. Fixed model specification (all constants fixed a priori; no GT-fitting, no grid search)

Let `p_c(e) = (n_c - rank_c(e) + 1) / n_c` be the length-normalized percentile evidence of entity `e` in frozen channel `c ∈ {metric, log, trace, topology}` (0 if absent).

### 3.1 Label-free reliability gate

Compute `max_shift` = maximum robust shift in MAD units over all metric series with ≥3 pre-onset and ≥1 post-onset samples, using the same `_robust_shift` definition as `evidence_rca/retrieval.py`.

- `METRIC_STRONG_MAD = 3.0` (matches the 3-MAD crossing rule already used in the frozen v1 metric channel).
- `MIN_METRIC_SERIES = 3`.
- If `max_shift ≥ 3.0` and `n_series ≥ 3` → arm **MACR** (metric-anchored causal re-ranking).
- Otherwise → arm **TDP** (topology-directed propagation).

The gate is a property of the case's own telemetry, not of the fault label.

### 3.2 Causal onset map (label-free)

For each entity `e`, `t_first(e)` = earliest post-onset timestamp among:
- first metric sample deviating by >3·scale from the pre-onset median (same scale as v1),
- first novel post-onset log template,
- first post-onset trace error span (`statusCode == "2"`) or duration > pre median + 3·scale.

`O(e) = 1` if `t_first(e) ≤ alert_timestamp`, else `0`. Rationale: a root cause manifests no later than the alert it triggers; downstream symptoms appear later.

### 3.3 Directed propagation consistency (label-free)

Let `symptom_leaders` be the top `TOP_SYMPTOMS = 5` entities by `max(p_metric, p_log, p_trace)` (excluding `e`).
`C(e) = max_{s in symptom_leaders} 1 / (1 + d_dir(e → s))`, where `d_dir` is the shortest directed path length in `case.topology`; `C(e) = 0` if no directed path exists. If the graph has no directed edges, fall back to undirected distance (dataset-agnostic safety). Unlike v1, the candidate itself is **not excluded** as a propagation source.

### 3.4 Arm MACR — Metric-Anchored Causal Re-ranking

Pool = top `POOL_SIZE = 30` entities by `p_metric`, plus all entities sharing a `service_family` with any entity in that pool that has `p_log > 0` or `p_trace > 0` (family corroboration; on RCA100 this adds nothing when family is identity).

For `e` in pool:
`S(e) = p_metric(e) * (1 + ALPHA_PROP * C(e) + BETA_ONSET * O(e)) + GAMMA_FAMILY * L(fam(e))`

with `ALPHA_PROP = 0.25`, `BETA_ONSET = 0.15`, `GAMMA_FAMILY = 0.10` (fixed a priori; multiplicative gating preserves metric sharpness), and
`L(fam) = max(max(p_log, p_trace) over entities in fam)`.

### 3.5 Arm TDP — Topology-Directed Propagation

For every entity `e` in `inventory`, compute `C_full(e) = max_{s in top10 symptom leaders} 1/(1 + d_dir(e → s))`, then
`S(e) = C_full(e) + TDP_METRIC_MIX * p_metric(e)` with `TDP_METRIC_MIX = 0.15`.

### 3.6 Output and deterministic tie-break

Rank all inventory entities: entities in the active arm's scored set ordered by descending `S`, then descending `p_metric`, descending `p_topology`, ascending `entity`; remaining inventory entities follow in the same order with `S = 0`. Export top 100 plus `component = ranking[0].entity`, `arm`, `channels`, onset/propagation diagnostics, and a compact evidence-cited `reason` + `reasoning_trace` (≤ `MAX_TRACE_STEPS = 5` steps) built only from observed metric names, novel log templates, trace status/duration, and directed topology edges. No label vocabulary is used.

## 4. Evaluation plan (frozen, evaluation-only after full verification)

Verification: 20/20 AIOps2025 shards and 6/6 RCA100 shards must pass external + inner SHA-256, manifest/checkpoint agreement, PIN, case-ID agreement, uniqueness, and zero worker errors before any score is read.

**AIOps2025 (400 cases, frozen `scripts/aiops2025_score.py`):**
- LA, TA (keyword lower bound), Exp, Eff, Final with 95% bootstrap CI; exact and family Retrieval@1/3/5/10/20/50/100.
- Paired Wilcoxon on per-case Final vs V8 (25.12), V9 (25.12), V10 (24.13), and paired McNemar on exact hit@5/@20 vs v1/v2 retrieval. Holm correction within each comparison family.
- Breakdown by fault category and injection level.

**RCA100 (103 cases, frozen `evaluation/scoring.py::rca100_final_score`):**
- EL, FI, RP, Final with 95% CI via the frozen scorer; exact and family Retrieval@K.
- GAMA Core 62.9 is reported only as a published reference point, **not** as a tuning target. The RCA100 golden 66/66 reproducibility check remains a regression test only.
- Breakdown by fault group where available in the frozen scorer.

**Label-free diagnostics:** arm distribution (MACR vs TDP), gate trigger rate, top-1 agreement between channels, inventory coverage, zero-error count.

## 5. Decision rules (declared now)

- **H1 (unified model viability):** RGCE-v3 improves AIOps2025 exact@20 over v2 (290/400) and reaches ≥ metric-only (304/400) with paired McNemar p < 0.05, while keeping RCA100 EL non-degenerate and deterministic.
- **H2 (regime separation):** the MACR and TDP arms are both exercised (>5% of cases each) and the TDP arm improves node-fault exact@20 over v2's 59/82.
- If H1 holds, proceed to a preregistered fault-type / explanation arm (FI/TA) built on the same frozen ranking.
- If H1 fails, report RGCE-v3 as a third negative ablation and pivot to an evidence-assessment (LLM adjudication) arm over the verified candidate pool.
- **No post-score tuning, no weight grid, no reranking of archived outputs.** Every change requires a new preregistration and fresh worker outputs.

## 6. Execution constraints

CPU only, 4 concurrent jobs per account across 5 accounts, `/kaggle/working` output-only, source extracted to `/kaggle/temp/rgce_v3`, payload contains no `gama/` inference module and no optional taxonomy imports. GitHub is the source of truth: the exact commit containing the notebooks is pushed before submission.
