# Core v2 label-free audit of the 400-case baseline

Date: 2026-12-13. Branch: `gama-core-v2` from `a694669`; frozen baseline: `d183d093e73ec88d30c91f34a79ab6913a63c471`. The scorer, preregistrations, and all frozen core modules were left unchanged.

## Leakage boundary

Audit inputs were only: source code, the 400 biological answers in `results/aiops2025/core/AIOPS_GAMA_core.{jsonl,csv}`, manifests/checkpoints, and the AIOps2025 fault taxonomy definition from published fault types. Ground truth was not opened. No error case was selected by comparing with labels; no parameter was tuned against AIOps2025 outcomes. All subsequent AIOps2025 runs are therefore **exploratory**, not confirmatory.

## 1. Four hundred existing outputs / execution errors

Parsed all 400 rows and the matching CSV.

- 400/400 answers, 400/400 CSV rows, 0 duplicate UUIDs, 0 empty `component`, 0 invalid timestamps.
- 0 row-level `error` entries; all four shard manifests report `n_errors = 0`. The phrase "audit 400 existing errors" therefore resolves to an audit of the existing output defects, not crashed cases.
- Fault-phrase prefix valid for 400/400 answers against the 20-type AIOps2025 taxonomy.
- `reasoning_trace`: 0 steps in 15 cases, 1 in 42, 2 in 55, 3 in 43, 4 in 45, 5 in 200. The 15 empty traces are a real output defect: those answers have no evidence line for the process score.
- Trace actions: 1239 `LoadMetrics`, 207 `TraceAnalysis`, 15 `LogSearch`. Log evidence is rare, so fixed equal-weight modality fusion can be fragile.
- Confidence is spread over the full range (min 0.0182, median 0.5707, max 1.0); low-confidence answers are not flagged in the submission output.
- 158/400 chosen components have a numeric pod suffix; 242 do not. 882/1460 reasoning steps name an entity other than the chosen component. This is expected when steps cite propagation evidence, but the output does not say whether the step is cause, propagation, or impact.

**Supported change:** export label-free output diagnostics (entity level, parent/host, joint candidate rank, evidence modalities, step role) without changing the benchmark submission schema. Do not change the baseline answer fields.

## 2. Adapter entity hierarchy

`data/aiops2025/loader.py` builds an AIOps case with services, pods (`apm.service`, `attributes.kind='pod'`), TiDB components, and `k8s.node` entities. `memberships` maps pod to service; hosting edges map node to pod. Two weaknesses are visible without labels:

1. `POD_RE = ^(.+)-(\d+)$` and `service_of()` are purely string-based. Names such as `aiops-k8s-03` are numeric-suffix names; if such a name arrives through a pod/log/trace field, it is collapsed to `aiops-k8s` even though it is a node identity. The `k8s.node` metric path protects nodes in the current release, but the rule itself is not entity-set aware.
2. The canonical case exposes topology and memberships but no explicit hierarchy map for downstream consumers. `gama/core/chain.py::_ids` silently treats service, `apm.svc`, and node names as path entities; pod and node levels are not distinguishable in the answer CSV.

**Supported change:** add `adapters/aiops2025_v2.py`, a non-invasive normalization layer that derives `level`, `parent`, and `host` from explicit topology/entity attributes and known node names, and restricts suffix stripping to pod-kind names. Do not rewrite the frozen loader.

## 3. Taxonomy

- 20 fault types: 15 service-level, 5 node-level; no conflicting role atoms within a type.
- All 400 answer phrases parse to a known type. No invalid type was emitted.
- General/special pairs remain intentionally ambiguous (`cpu_stress` vs `jvm-cpu-stress`; `jvm-exception` vs `erroneous-code`; `network_*` vs `node_network_*`); the frozen fingerprint order resolves ties general-before-special.
- The submission CSV contains only `fault_type`; the posterior's joint entity×type candidates (`entity_rank`, `type_rank`, `top`) stay in internal diagnostics and are not exported to the scored output.

**Supported change:** add a joint entity–fault *diagnostic* view that preserves the frozen ordering and enforces taxonomy-level consistency; do not alter type priors or fingerprint roles.

## 4. Evidence extraction

`gama/core/evidence.py` computes calibrated continuous, categorical, availability, and optional trace-structure observations. The single fixed cross-modal corroboration term in `gama/core/belief.py::mm_loglik` counts modalities but does not adapt to how much evidence of each modality is actually testable in a case. The output audit shows 15 empty evidence traces and strong metric dominance (1239/1461 trace actions).

**Supported change:** add deterministic adaptive fusion on already-extracted evidence, weighting a modality by its observed share with a fixed shrinkage floor. No new threshold is fitted on AIOps2025 labels.

## 5. Belief and ranking

The baseline already performs joint Bayesian inference over `(entity, type)` plus `h0`, with EM-estimated propagation probability and onset precedence. No arithmetic defect was found. The missing piece is separation: posterior candidates are computed but the submitted row keeps only the argmax entity and type, without entity level, hierarchy relation, candidate pairs, or low-confidence flag. No recalibration is justified by label-free data.

**Supported change:** re-rank the *exported* candidates only; keep the frozen posterior and frozen argmax as the default. Any v2 re-ranking must be reproducible from config and disabled unless explicitly requested.

## 6. Outputs

The JSONL submission schema (`uuid`, `component`, `reason`, `time`, `reasoning_trace`) is required by the registered scorer and must stay byte-compatible. The CSV diagnostic is the correct place for Core v2 fields. Checkpoint ZIP, SHA-256 sidecars, and manifest behavior from `d183d09` are retained unchanged.

## Conclusion

The audit does not support replacing the frozen core or fitting a new model. It supports an additive, switchable Core v2 that normalizes hierarchy, exports joint diagnostics, adapts evidence fusion using only label-free coverage, and checks temporal precedence using already-computed onset times. Every one of these is tested with synthetic fixtures before any AIOps2025 exploratory notebook is run.
