# Core v2 ablation plan

All rows use the same pinned commit on branch `gama-core-v2`, the same dataset permissions, CPU only, and the registered frozen scorer. AIOps2025 results are exploratory; the confirmatory baseline is `d183d09` (`aiops2025-core-run-v1`). Each variant runs all 400 cases once under a unique Kaggle target and output name, so there are no duplicate or overlapping case runs.

| ID | Config | Changes vs frozen core | Kaggle account | Output name | Purpose |
|---|---|---|---|---|---|
| A0 | n/a (`d183d09`) | None. Frozen core. | already completed | `AIOPS_GAMA_core` | Reference; not rerun. |
| A1 | `config/core_v2/adapter_hierarchy.json` | Explicit hierarchy normalization and diagnostic export; **no rerank**. | `achmadsolaeman` | `AIOPS_CORE_V2_ADAPTER_HIER` | Control: does adding hierarchy metadata alone change nothing? |
| A2 | `config/core_v2/joint.json` | A1 + joint entity–fault candidate export; allow top-joint rerank. | `monalesa` | `AIOPS_CORE_V2_JOINT` | Test joint inference effect. |
| A3 | `config/core_v2/fusion.json` | A2 + deterministic label-free modality fusion. | `monalesasule` | `AIOPS_CORE_V2_FUSION` | Test adaptive fusion effect. |
| A4 | `config/core_v2/temporal.json` | A2 + onset-precedence adjustment. | `solaemanachmad` | `AIOPS_CORE_V2_TEMPORAL` | Test temporal causal check effect. |
| A5 | `config/core_v2/integrated.json` | A1–A4 together. | `uptbahasaumk` | `AIOPS_CORE_V2_INTEGRATED` | Integrated Core v2. |

`septiyorini` is excluded: dataset access was denied in a dry validation and was not bypassed.

## Frozen constants (not fitted on AIOps2025 labels)

- Fusion: `floor=0.25`, `beta=0.15`, `cap=2.0`. A modality's shrunk evidence share reweights only local candidate evidence; no evidence means no change.
- Temporal: `tolerance_s=60`, `gamma=0.25`. The 60-second tolerance matches the frozen core's `ONSET_TOL`; no new temporal learner.
- Reranking: allowed only when a config explicitly sets `allow_rerank`; otherwise the frozen argmax is retained.
- Hierarchy: taxonomy-level consistency only; service faults may point to pods (A4), node faults must point to nodes.

## Reported ablation columns

The diagnostic CSV adds `component_level`, `parent_service`, `host_node`, `taxonomy_level`, `joint_candidates`, `modality_support`, `core_v2_config`, `v2_top_entity`, `v2_top_type`, and `v2_top_score`. The benchmark JSONL schema is unchanged.

## Interpretation guardrail

Differences against the frozen AIOps2025 baseline are descriptive only. Adoption requires the independent held-out RCAEval rule in `docs/core_v2_exploratory_plan.md`.
