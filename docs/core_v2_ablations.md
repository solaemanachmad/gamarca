# Core v2 ablation plan

All rows use the same pinned commit on branch `gama-core-v2`, the same dataset permissions, CPU only, and the registered frozen scorer. AIOps2025 results are exploratory; the confirmatory baseline is `d183d09` (`aiops2025-core-run-v1`). The original one-run-per-variant attempt was cancelled by the Kaggle 12-hour limit after 113–127 cases per variant; the corrected plan therefore uses 8 shards of 50 cases per variant, with unique Kaggle targets and output names and no duplicate or overlapping case runs. See `docs/core_v2_sharded_execution.md`.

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

## Revised run grid after the 12-hour timeout

Each ablation now has eight 50-case runs instead of one 400-case run:

| ID | Notebook pattern | Kaggle target pattern | Output name pattern |
|---|---|---|---|
| A1 | `notebooks/aiops2025_core_v2_adapter_hierarchy_shard{k}of8.ipynb` | `achmadsolaeman/core-v2-adapter-hier-s{k}` | `AIOPS_CORE_V2_ADAPTER_HIER_S{k}` |
| A2 | `notebooks/aiops2025_core_v2_joint_shard{k}of8.ipynb` | `monalesa/core-v2-joint-s{k}` | `AIOPS_CORE_V2_JOINT_S{k}` |
| A3 | `notebooks/aiops2025_core_v2_fusion_shard{k}of8.ipynb` | `monalesasule/core-v2-fusion-s{k}` | `AIOPS_CORE_V2_FUSION_S{k}` |
| A4 | `notebooks/aiops2025_core_v2_temporal_shard{k}of8.ipynb` | `solaemanachmad/core-v2-temporal-s{k}` | `AIOPS_CORE_V2_TEMPORAL_S{k}` |
| A5 | `notebooks/aiops2025_core_v2_integrated_shard{k}of8.ipynb` | `uptbahasaumk/core-v2-integrated-s{k}` | `AIOPS_CORE_V2_INTEGRATED_S{k}` |

Here `k = 0..7`. Submit one shard index per wave across the five accounts; eight sequential waves complete all 40 runs without exceeding one active run per account. Partial outputs from the cancelled single-run attempt are excluded from merge and scoring.
