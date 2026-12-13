# Core v2 literature review: primary sources and actual applicability

Scope: literature review only for the `gama-core-v2` branch. The frozen baseline is `d183d09`
(`aiops2025-core-run-v1`); the registered scorer and both preregistrations are unchanged. No AIOps2025
label was read to select, tune, or reject any variant. All method choices below are justified by code
audit, label-free output structure, synthetic tests, or independent benchmark plans.

## Summary table

| Source | Primary paper / code | Mechanism | Actual applicability to Core v2 |
|---|---|---|---|
| MicroRCA | Wu, Tordsson, Elmroth & Kao, NOMS 2020, doi:10.1109/NOMS47738.2020.9110353; code: `elastisys/MicroRCA` | Birch anomaly detection on service invocation latency; directed attributed graph of services and hosts; edge weights from latency correlations and container/host resource correlations; reversed graph with personalized PageRank ranking | Supports topology-aware ranking and host/service attribution, but the released code expects fixed prefix-named CSVs, excludes DB/rabbitmq nodes, and requires tuning `alpha` and `ad_threshold`. Not copied. GAMARCA already has propagation and topology paths; v2 only adds explicit hierarchy metadata. |
| MicroRank | Yu et al., WWW 2021, doi:10.1145/3442381.3449905; code: `LGU-SE-Internal/MicroRank` / `IntelligentDDS/MicroRank` | Extracts service latency from traces; anomaly detection; combines PageRank with extended spectrum analysis (`dstar2`, `ochiai`, etc.) to rank service instances | Supports trace-origin evidence and instance-level ranking. Its README warns about unsuitable anomaly detection, large systems, intermittent failures, and broken traces. AIOps2025 traces are sampled/filtered, so full MicroRank is not adopted; the existing trace module remains, with v2 exporting modality and hierarchy diagnostics. |
| BARO | Pham, Ha & Zhang, FSE 2024 / PACMSE 1(FSE):2214–2237, doi:10.1145/3660805; code: `phamquiluan/baro` | Multivariate Bayesian online change-point detection (`bocpd`) plus `robust_scorer`; input is a time-indexed DataFrame of `<service>_<metric>` columns; ranks metric-level root causes | Supports the *idea* of temporal change evidence, but BOCPD would need label-free calibration and its metric-only format loses AIOps2025 logs/traces/pod hierarchy. We do not import or train BARO. The v2 temporal module uses the baseline's already-computed onset times and topology precedence only. |
| RCAEval | Pham et al., WWW 2025, doi:10.1145/3701716.3715290; arXiv:2412.17015; code/data: `phamquiluan/RCAEval` | 9 datasets / 735 real failure cases across Online Boutique, Sock Shop, Train Ticket; RE1 metrics, RE2/RE3 metrics+logs+traces; AC@k, Avg@k; 15 baselines including BARO, CIRCA, RUN, MicroRank, multi-source variants | This is the independent development/held-out benchmark, not a source of AIOps2025 answer keys. Recommended: RE2 (multi-source, resource/network) for development, RE3 (code-level, stack traces) for robustness; hold out systems or fault categories for final evaluation. No RCAEval label is used for AIOps2025 tuning here. |
| CIRCA | Li et al., KDD 2022, doi:10.1145/3534678.3539041; arXiv:2206.05871; code: `NetManAIOps/CIRCA` / `vishalbelsare/CIRCA` | Root cause = intervention: `P_m(V_i | pa(V_i)) != L_1(V_i | pa(V_i))`. Builds a structural graph from call graph + Traffic/Saturation/Latency/Errors meta-metrics; regression residuals; descendant adjustment prefers upstream causes | Strong conceptual basis for temporal causal reasoning, but requires an accurate CBN, fault-free reference history, metric-to-meta mapping, and causal assumptions (DAG, Markovian, faithfulness). Direct implementation would be a new tuned model. v2 implements only a conservative, fixed onset-precedence check on evidence the baseline already computes. |
| RUN | Lin, Chang, Wang, Wang & Peng, AAAI 2024; arXiv:2402.01140; code: `zmlin1998/RUN` | Self-supervised neural Granger causal discovery with contrastive learning; DLinear-style encoder; time-series forecasting to infer causal graph; personalized PageRank for top-k | Not applicable under the stated CPU/no-LLM/no-paid-API constraints without a new training pipeline. Its lagged-cause principle supports keeping onset order in v2; no neural component is copied. |
| MRCA | Wang, Zhu, Fu, Ma & He, ASE 2024, doi:10.1145/3691620.3695485; code: `ddd87613/MRCA` | Multi-modal (traces, logs, metrics) metric-level RCA; models service anomaly state and anomaly intensity; separate service-level and metric-level evaluation; PyTorch 1.13.1 feature learning | Supports adaptive multi-source evidence fusion and finer output granularity. Its learned feature pipeline is not adopted (no new training). v2 uses a deterministic, label-free modality-coverage weighting of evidence already extracted by the frozen core and exports hierarchy/joint-rank diagnostics. |
| MicroRCA-Agent | Tang et al., arXiv:2509.15635; code `tangpan360/MicroRCA-Agent` | Drain log parsing, Isolation Forest + status-code trace checks, two-stage LLM summaries, cross-modal LLM prompts | **Excluded**: it explicitly requires LLM agents. The approved experiment forbids LLM/GPU/paid APIs. Retained only as context showing why deterministic multimodal fusion is the feasible v2 path. |

## Decision rule used for Core v2

A literature idea is implemented only when all three hold:

1. the audit identifies a concrete label-free defect or missing diagnostic in the frozen core;
2. it can be implemented without changing the frozen algorithm, scorer, preregistration, or AIOps2025 labels;
3. it can be tested synthetically or on independent development data before any exploratory AIOps2025 run.

This leaves four implementable additions: explicit entity hierarchy, joint entity–fault diagnostic ranking,
deterministic adaptive evidence fusion, and onset-based temporal consistency. Integrated Core v2 is the
orchestration of those four over the unchanged baseline, plus an adapter-normalization pass. MicroRCA's
PageRank, MicroRank's spectrum analysis, BARO's BOCPD, CIRCA's regression intervention test, RUN's neural
Granger discovery, and MRCA's learned multimodal encoder are **not** reimplemented here.

## Citation notes

- MicroRCA code README: https://github.com/elastisys/MicroRCA
- MicroRank code and paper: https://github.com/LGU-SE-Internal/MicroRank
- BARO code: https://github.com/phamquiluan/baro
- RCAEval paper: https://arxiv.org/abs/2412.17015 ; code: https://github.com/phamquiluan/RCAEval
- CIRCA paper: https://arxiv.org/abs/2206.05871 ; code: https://github.com/NetManAIOps/CIRCA
- RUN paper: https://arxiv.org/abs/2402.01140 ; code: https://github.com/zmlin1998/RUN
- MRCA paper: https://doi.org/10.1145/3691620.3695485 ; code: https://github.com/ddd87613/MRCA
- MicroRCA-Agent paper: https://arxiv.org/abs/2509.15635
