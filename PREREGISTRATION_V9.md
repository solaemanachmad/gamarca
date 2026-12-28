# PREREGISTRATION V9.0 — candidate-recall diagnostic

## Status

Diagnostic-only extension of frozen V8. No new model score is being optimised and no inference rule is changed. This document is frozen before the V9.0 diagnostic execution and before candidate recall is computed.

V9.0 implementation PIN: `40a6f4e790df5f7a660059f2ff0faa2d8c0493b6`. The parent inference code is unchanged; only AIOps-gated diagnostic serialization and a topology-distance helper used solely by the runner are added. Gates passed before the first execution: full pytest 17/17 (including RCA100 golden 66/66), AIOps ontology 6/6, scorer SHA unchanged.

Execution correction (2026-12-28): all 20 initial shards failed after inference because the diagnostic serializer called `callee_map` without importing it. No V9 prediction from that attempt is usable. Hotfix PIN `8eac399` changes only that import and adds an end-to-end runner regression test; inference, submission fields, priors, ontology, calibration, and scorer are unchanged. Re-execution gates: pytest 18/18, RCA100 golden 66/66, AIOps ontology 6/6.

## Frozen parent artifacts

- V8 code PIN: `f3b45a10dfe1cbf6aeaa716a5495eb185c37dc34`
- V8 preregistration: `de781e0`
- AIOps2025 scorer SHA-256: `d0ccc357b3f490b4e380370729a259df548e231968b71f4034f6e097dc806c6c`
- RCA100 golden snapshot: `tests/snapshots/gama_golden.json`, required 66/66 under `PYTHONHASHSEED=0`
- Dataset: `achmadsolaeman/aiops2025`, 400 cases

## 1. Question

Does the correct root entity remain in the Bayesian model's candidate shortlist?

V7 and V8 changed ontology and calibration, but neither established whether the remaining root-entity error is a ranking error (correct entity present but not first) or a candidate-generation/evidence error (correct entity absent even from the shortlist). This distinction determines whether a topology prior or an LLM reranker can help.

## 2. Intervention: export only

The inference implementation, priors, ontology, evidence rules, calibration constants, and scorer are byte-identical in behaviour to V8. The only additions are diagnostic serialization:

1. Export `decide()`'s existing marginal `entity_rank` (at most five entities, each with level, marginal probability, and top three conditional types) to the per-case CSV as `entity_rank_json`.
2. Export a `topology_distance_json` map for those candidates. Distance is the shortest directed service-call distance from the candidate to the alerted service. Distance 0 means the candidate is the alerted service. For a node, distance is one plus the minimum service-call distance among services hosted by that node. `null` means no directed path exists in the extracted call graph.
3. Do not add fields to the benchmark submission JSONL. Do not use topology distance in inference.

These additions do not change any prediction. A mandatory post-execution identity check compares all 400 `(component, reason, time, reasoning_trace)` records against the frozen V8 output; all four fields must match exactly.

## 3. Execution

Twenty CPU Kaggle shards, 20 cases each, 5 accounts x 4 concurrent CPU jobs, `mode=create`, self-contained source payload extracted to `/kaggle/temp/gamarca`, `/kaggle/working` output-only. No GitHub clone from the kernel. Dataset ground truth is not read by the runner.

## 4. Diagnostic analysis

Ground truth is used only after all 20 shards are downloaded and verified. The analysis is diagnostic, not a tuning loop.

Primary quantities:

- exact root-entity top-1 accuracy, using the same entity matching semantics as the frozen scorer;
- candidate recall at k = 1, 3, 5;
- number and percentage of top-1 errors for which the correct entity occurs at ranks 2-5;
- recall stratified by fault category and injection level;
- association between topology distance and candidate presence, reported descriptively;
- probability mass of the candidate shortlist and its relationship to correctness.

No thresholds, weights, topology priors, prompts, or model constants may be selected from these results within V9.0. V9.1 requires a separate preregistration.

## 5. Predeclared interpretation

- High top-5 recall with low top-1 accuracy supports testing a topology-aware reranker or constrained LLM auditor in V9.1.
- Low top-5 recall indicates that a shortlist-only reranker cannot solve the problem; evidence extraction or candidate generation must be addressed first.
- Topology-distance association may motivate a V9.1 hypothesis, but the distance coefficient must be fixed in that preregistration rather than fitted here.
- An unchanged prediction identity check is required. Any mismatch invalidates V9.0 as a pure diagnostic and must be investigated before analysis.

## 6. Gates

- [x] V9.0 code commit SHA recorded
- [x] RCA100 golden 66/66
- [x] Full pytest and AIOps ontology structural tests pass
- [x] Scorer SHA unchanged
- [ ] 20 shards verified, 400 unique cases, zero errors
- [ ] Prediction identity against V8: 400/400 exact
- [ ] Candidate recall analysis completed without changing V9.0 inference
