# Preregistration — EVIDENCE-RCA retrieval and entity-resolution audit

## Purpose

This is a new research line. It does not import, execute, or modify GAMA inference. The existing dataset adapter is reused only as a telemetry reader. The objective is to determine whether deterministic multi-signal retrieval can cover the true root-cause entity before any reranker or LLM is designed.

## Fixed audit design

For each AIOps2025 case:

1. Read the five-hour pre-onset history and the announced anomaly window through the existing dataset adapter.
2. Enumerate every entity present in metrics, logs, traces, or topology.
3. Compute four independent, label-free retrieval channels:
   - **Metric:** robust post-onset shift from the pre-onset median, scaled by pre-onset MAD. The score is the maximum absolute robust shift over available metrics. Ties use the earliest threshold-crossing time and then entity name.
   - **Log:** post-onset count of log templates absent from pre-onset history. Templates normalize numbers, UUIDs, IP addresses, and hexadecimal values. Ties use entity name.
   - **Trace:** post-onset robust shift in error rate and duration, using the same median/MAD construction. The score is the maximum shift. Ties use entity name.
   - **Topology/onset propagation:** entities connected by hosting or service membership to any metric/log/trace channel leader are included as a separate propagation channel. It does not alter the other channels.
4. Combine channels using fixed reciprocal-rank fusion with `k=60`, one vote per channel, without learned weights. Export the first 100 entities and all channel ranks.
5. Export entity aliases and unresolved-name counts for a separate entity-resolution audit.

No ground-truth field is read by the audit worker. No threshold, channel weight, or fusion parameter is fitted. The generic robust-shift threshold used only for onset timestamps is 3 MAD; retrieval itself uses continuous ranks.

## Evaluation after execution

Only after the frozen audit outputs are verified:

- Retrieval@1/3/5/10/20/50/100 for the complete candidate ranking.
- Recall separately for exact entities and service-family equivalence.
- Candidate recall by fault category and injection level.
- Ablation of metric-only, log-only, trace-only, and fixed fusion.
- Entity-resolution failures where the ground-truth name is absent from the observed entity inventory.
- Comparison of retrieval ceiling with the GAMA/V9 top-5 ceiling.

Ground-truth-bearing per-case files remain private. Only aggregate results are published.

## Execution and verification

20 contiguous shards of 20 cases each; 400 unique cases; CPU only; five Kaggle accounts with four concurrent jobs per account. Every archive must pass SHA-256, manifest/checkpoint agreement, case-ID agreement, uniqueness, and zero-error checks before evaluation.

## Decision rule

- If Retrieval@100 is high but Retrieval@5 is low, prioritize reranking or LLM evidence assessment.
- If Retrieval@100 is low, prioritize telemetry extraction, entity resolution, or candidate generation.
- If exact recall is low but service-family recall is high, prioritize replica/entity-level attribution.
- No model is declared successful from aggregate score alone; retrieval and entity-resolution ceilings must both be reported.
