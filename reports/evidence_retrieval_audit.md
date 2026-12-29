# EVIDENCE-RCA retrieval and entity-resolution audit — 400-case results

**Status:** VERIFIED_NEGATIVE_BASELINE. No GAMA inference code is imported or executed. The retrieval worker, its thresholds, channel votes, and RRF `k=60` were frozen before execution in `PREREGISTRATION_EVIDENCE_RCA_AUDIT.md`; no parameter was fitted after seeing ground truth. Per-case ground-truth files remain private; only aggregates are reported here.

## Execution and verification

| Item | Value |
|---|---|
| Code PIN | `98baf09a72cd1f0dd793700549884c70ac3a6a92` |
| Payload SHA-256 | `7a842d9c2d8d1ac1d1012ad7a0599fdd64d10efb835c847e4c3742208a545108` |
| Shards / cases | 20 contiguous shards × 20 cases = 400 unique cases |
| Worker errors | 0 (`fresh=true`, `n_errors=0` in every manifest and checkpoint) |
| Archive checks | external ZIP SHA-256, inner SHA-256, manifest/checkpoint case & finish agreement, PIN, case-ID agreement with ground truth, cross-shard uniqueness: all pass |
| Verification script | `scripts/verify_evidence_retrieval_artifacts.py` → `results/aiops2025/evidence_verification.json` |

## Entity resolution

Every ground-truth target component is present in the observed entity inventory: **400/400 (100%)**. There are no missing-entity or unresolved-name failures. Candidate inventory size is 52–58 entities per case (mean 57.7 in the fusion ranking). The bottleneck is therefore **ranking**, not candidate generation or telemetry coverage.

## Retrieval@K on the frozen fusion ranking (exact / service-family)

Service-family equivalence strips a trailing `-<replica>` suffix from both the target and the ranked entity.

| K | Exact hit | Family hit |
|---:|---:|---:|
| 1 | 8 (2.00%) | 85 (21.25%) |
| 3 | 13 (3.25%) | 109 (27.25%) |
| 5 | 16 (4.00%) | 137 (34.25%) |
| 10 | 19 (4.75%) | 157 (39.25%) |
| 20 | 68 (17.00%) | 252 (63.00%) |
| 50 | 390 (97.50%) | 393 (98.25%) |
| 100 | 400 (100%) | 400 (100%) |

## Channel ablation (frozen channels, same 400 cases)

`exact@K` uses `targets(gt)` verbatim; `family@K` uses replica-stripped equivalence. Channel sizes are short by construction.

| Channel | Mean entities | GT target in channel | exact@1 | exact@5 | exact@20 | family@1 | family@5 | family@20 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| metric | 55.7 | 380 | 32 | 128 | 304 | 72 | 193 | 337 |
| topology/propagation | 52.0 | 400 | 41 | 80 | 294 | 69 | 149 | 322 |
| log (novel templates) | 14.5 | 45 | 1 | 8 | 45 | 56 | 107 | 211 |
| trace (error/duration) | 17.4 | 23 | 7 | 10 | 23 | 64 | 115 | 164 |
| **fixed RRF fusion (k=60)** | 57.7 | 400 | **8** | **16** | **68** | **85** | **137** | **252** |

Full exact/family @1/3/5/10/20/50/100 for every channel is in `results/aiops2025/evidence_ablation.json`; per-category and per-level counts are in `results/aiops2025/evidence_retrieval_summary.json`.

**Central finding:** the fixed equal-vote RRF fusion is *worse* than metric-only and topology-only at almost every cutoff (exact@20: 68 vs 304 and 294; exact@5: 16 vs 128 and 80). Its top-20 overlaps the metric channel's top-20 by only 8.69/20 entities on average. Mechanically, with `k=60` and short channel lists (14–58 entities), every reciprocal-rank term lies in a narrow band around `1/61`–`1/120`; fusion therefore behaves like "present in many channels" voting and dilutes sharp metric shifts with broad topology propagation and sparse log/trace lists. This is a design diagnosis of the frozen rule, not a tuned alternative.

## Breakdown by fault category and level

Counts are out of the category total; `exact@20` / `family@20` / `metric@20` shown.

| Fault category | n | exact@20 | family@20 | metric@20 |
|---|---:|---:|---:|---:|
| dns fault | 21 | 7 | 21 | 15 |
| erroneous change | 21 | 1 | 21 | 20 |
| io fault | 28 | 1 | 1 | 27 |
| jvm fault | 55 | 24 | 54 | 42 |
| misconfiguration | 18 | 0 | 11 | 8 |
| network attack | 73 | 3 | 73 | 73 |
| node fault | 82 | 3 | 5 | 64 |
| pod fault | 60 | 11 | 28 | 20 |
| stress test | 42 | 18 | 38 | 35 |

| Instance level | n | exact@20 | family@20 | metric@20 |
|---|---:|---:|---:|---:|
| node | 82 | 3 | 5 | 64 |
| pod | 123 | 50 | 63 | 70 |
| service | 195 | 15 | 184 | 170 |

Node faults are the clearest failure mode: the metric channel ranks the exact ground-truth node entity in the top 20 for 64/82 cases, while the fused ranking succeeds in only 3/82. Service-level network attacks and DNS faults are recovered at family level (73/73 and 21/21) but not at exact replica level.

## Comparison with the V9 candidate ceiling

Using the same `targets(gt)` exact-string criterion on the same 400 cases:

| Method | @1 | @3 | @5 |
|---|---:|---:|---:|
| V9 GAMA candidate ranking (frozen V9 diagnostic) | 98 (24.50%) | 153 (38.25%) | 185 (46.25%) |
| EVIDENCE-RCA frozen RRF fusion | 8 (2.00%) | 13 (3.25%) | 16 (4.00%) |
| EVIDENCE-RCA metric channel alone | 32 (8.00%) | 87 (21.75%) | 128 (32.00%) |
| EVIDENCE-RCA topology channel alone | 41 (10.25%) | 57 (14.25%) | 80 (20.00%) |

The frozen four-channel fusion does not beat the V9 candidate ranking; neither does any single retrieval channel at @1–@5. This is a negative result for the specific fixed fusion rule, while the 400/400 entity inventory confirms that AIOps2025 telemetry supports full candidate coverage.

## Decision-rule application and next step

Per the preregistered decision rule: Retrieval@100 is high (400/400) and Retrieval@5 is low (16/400 exact, 137/400 family), while entity resolution is perfect (400/400). The rule points to **ranking / evidence assessment**, but the channel ablation shows the immediate defect is the fusion rule itself: equal-vote RRF with `k=60` over very uneven channel lengths suppresses the informative metric and topology signals.

Following the preregistration, no fusion parameter was re-tuned on these 400 cases. This audit is retained as the frozen negative baseline for a subsequently preregistered fusion/evidence-scoring design (e.g., length-normalized rank combination, channel gating on detected anomaly, or an explicit LLM evidence assessment over the verified top-20 candidate set). Any new design must be preregistered and evaluated on fresh worker outputs, not by re-ranking these archived outputs.
