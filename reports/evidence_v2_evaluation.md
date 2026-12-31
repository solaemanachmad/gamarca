# EVIDENCE-RCA v2 — Evaluation Report (400 AIOps2025 cases)

**Status:** preregistered, frozen, verified — negative ablation #2 relative to the best single channel, but a large verified gain over v1 fusion.
**Preregistration:** `PREREGISTRATION_EVIDENCE_RCA_V2.md` (decision rule in §Decision rule).
**Code PIN:** `7b2c8d1`; **notebook PIN:** `a56e58f0f89dddf893eb0f7f605eb8e860dd43dc`; **payload SHA-256:** `a4d4a9a1c1e130a6f44684775169efe310ff793c108279f879faf36a13aace96`.
**Verification:** `results/aiops2025/evidence_v2_verification.json` — 20/20 shards, 400 unique cases, external + inner SHA-256, manifest/checkpoint agreement, payload PIN, GT case-ID agreement, 0 worker errors.

## 1. Retrieval@K (exact entity and service family)

| K | v1 RRF exact | v2 dominant exact | v1 family | v2 family |
|---:|---:|---:|---:|---:|
| 1 | 8 | **30** | 85 | **129** |
| 3 | — | **71** | — | **176** |
| 5 | 16 | **106** | 137 | **204** |
| 10 | — | **194** | — | **273** |
| 20 | 68 | **290** | 252 | **339** |
| 50 | 390 | 377 | 393 | 387 |
| 100 | 400 | 400 | 400 | 400 |

`target_present` = **400/400** (unchanged inventory, no entity-resolution failure).

## 2. Paired McNemar: v2 vs v1 (same 400 cases, exact two-sided)

| Metric | v1 | v2 | v2 only | v1 only | p |
|---|---:|---:|---:|---:|---:|
| exact hit@5 | 16 | 106 | 94 | 4 | < 1e-15 |
| exact hit@20 | 68 | 290 | 239 | 17 | < 1e-15 |
| family hit@5 | 137 | 204 | 88 | 21 | < 1e-15 |
| family hit@20 | 252 | 339 | 104 | 17 | < 1e-15 |

The length-normalized dominant-evidence fusion fixes the v1 RRF `k=60` popularity-voting failure decisively.

## 3. Channel ablation (channels byte-identical to v1)

| Channel | exact@1 | exact@5 | exact@20 | family@20 |
|---|---:|---:|---:|---:|
| metric | 32 | 128 | **304** | 337 |
| topology | 41 | 80 | 294 | 322 |
| log | 1 | 8 | 45 | 211 |
| trace | 7 | 10 | 23 | 164 |
| v1 RRF fusion | 8 | 16 | 68 | 252 |
| **v2 fusion** | 30 | 106 | **290** | **339** |

v2 exact@20 = 290 **does not exceed** the best single channel (metric = 304), so the preregistered decision rule classifies v2 as a **second negative ablation** for deterministic rank fusion. v2 does surpass every single channel on family@20 (339) and v1 on every metric. It also remains below the V9 candidate ceiling at small K (V9 top-1 98, top-3 153, top-5 185).

## 4. Breakdown by fault category (exact@20)

| Fault category | n | v2@20 | metric@20 | topology@20 |
|---|---:|---:|---:|---:|
| dns fault | 21 | 15 | 15 | 16 |
| erroneous change | 21 | 20 | 20 | 21 |
| io fault | 28 | 23 | 27 | 2 |
| jvm fault | 55 | 41 | 42 | 45 |
| misconfiguration | 18 | 7 | 8 | 10 |
| network attack | 73 | 72 | 73 | 73 |
| node fault | 82 | 59 | 64 | **82** |
| pod fault | 60 | 21 | 20 | 19 |
| stress test | 42 | 32 | 35 | 26 |

By level: node 59/82, pod 63/123, service 168/195.

## 5. Mechanistic interpretation and next step

- The topology channel alone ranks the exact node-fault entity in the top 20 for **82/82** node cases and reaches exact@20 = 294 overall, while the metric channel dominates io/stress/service cases. v2's fixed `0.10 * p_topology` plus `max(metric, log, trace)` is too weak to preserve topology's node-fault advantage and too coarse to preserve metric's sharpness on io faults — hence 290 vs 304.
- Per the decision rule, **no fusion weight was tuned against ground truth** and no reranking of the archived outputs was performed. The next preregistered step is an **evidence-assessment layer** over the verified candidate pool (label-free channel-reliability estimation or LLM adjudication), rather than another rank-fusion variant.

All ground-truth-bearing per-case files remain private; only aggregates are published here.
