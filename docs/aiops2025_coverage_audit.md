# AIOps2025 label-free coverage audit (Step 1)

Commit: `d1abe19` · `DATASET_PROFILE=aiops2025`
Scope: static audit of code + preregistration only. **No ground truth, no model run, no score opened.** All findings are label-free.

## Headline findings

1. **There are 20 fault types, not 18.** `PREREGISTRATION_AIOPS2025.md` A5 and the prose call it "18 AIOps2025 fault types", but both the A5 table and `data/aiops2025/taxonomy.py:19–46` define 20. Uniform chance TA is therefore ~1/20 = 0.05, not 1/18 = 0.056.
2. **Only 17 distinct fingerprint classes exist.** Three pairs are byte-identical after set normalization of `(key, sup, may, con)`:
   - `jvm-exception` == `erroneous-code` (order 5 vs 13)
   - `network_loss` == `network_corrupt` (order 9 vs 10)
   - `node_network_delay` == `node_network_loss` (order 18 vs 19)

   Because `decide()` resolves exact ties by fingerprint order ("general before special"), the earlier member of each pair can never lose to the later one on evidence. The later three types are effectively unreachable.
3. **Six pairs share an identical key set** (12 of 20 types, 60%). `Model.testable()` admits both with the same `q`; separation depends entirely on `sup`/`con` likelihood weights, not on the key gate.
4. **No key atom is structurally impossible.** Every key atom referenced by the 20 fingerprints is emittable by the frozen core under `aiops2025` (75-emittable-atom universe). So TA = 0.0925 is **not** caused by a key atom absent from the signal vocabulary; it is caused by *indistinguishability* and weak discriminative evidence (self-audit #7 already noted no JVM metrics and no Kubernetes events, so `jvm-gc` and `pod_kill` rely on indirect evidence).
5. **Three phrase-substring collisions bias TA asymmetrically.** The scorer tests `description in first_20_words(reason)` after `-`/`_` → space normalization. `phrase("cpu_stress") = "cpu stress"` is a substring of `phrase("jvm-cpu-stress") = "jvm cpu stress"`; likewise `"network delay" ⊂ "node network delay"` and `"network loss" ⊂ "node network loss"`. Predicting the more specific type can earn TA on a general ground-truth description; the reverse cannot. TA is therefore potentially *inflated* by over-predicting specific phrases, which makes the observed 0.0925 even weaker evidence of type competence.

## Coverage matrix (all 20 types)

`key` atoms; `miss` = atoms absent from the emittable universe (all `-`); `dup` = exact fingerprint duplicate; `keyset` = identical-key partner.

| # | Type | Level | Key atoms | miss | keyset partner | dup |
|---:|---|---|---|---|---|---|
| 1 | `cpu_stress` | service | `svc_cpu_rise` | - | `jvm-cpu-stress` | |
| 2 | `memory_stress` | service | `svc_mem_rise` | - | | |
| 3 | `jvm-cpu-stress` | service | `svc_cpu_rise` | - | `cpu_stress` | |
| 4 | `jvm-gc` | service | `msg_gc`, `svc_gc_rise` | - | | |
| 5 | `jvm-latency` | service | `svc_latency_rise` | - | `network_delay` | |
| 6 | `jvm-exception` | service | `http5xx`, `svc_error_rise` | - | `erroneous-code` | **yes** |
| 7 | `pod_failure` | service | `msg_refused`, `svc_request_drop` | - | `pod_kill` | |
| 8 | `pod_kill` | service | `msg_refused`, `svc_request_drop` | - | `pod_failure` | |
| 9 | `network_delay` | service | `svc_latency_rise` | - | `jvm-latency` | |
| 10 | `network_loss` | service | `msg_timeout`, `svc_error_rise` | - | `network_corrupt` | **yes** |
| 11 | `network_corrupt` | service | `msg_timeout`, `svc_error_rise` | - | `network_loss` | **yes** |
| 12 | `dns-error` | service | `msg_dns` | - | | |
| 13 | `target_port_misconfig` | service | `msg_refused`, `trace_err_origin` | - | | |
| 14 | `erroneous-code` | service | `http5xx`, `svc_error_rise` | - | `jvm-exception` | **yes** |
| 15 | `io-fault` | service | `svc_disk_rise` | - | | |
| 16 | `node_cpu` | node | `node_cpu_rise` | - | | |
| 17 | `node_memory` | node | `node_mem_rise` | - | | |
| 18 | `node_disk` | node | `node_disk_rise` | - | | |
| 19 | `node_network_delay` | node | `node_net_drop`, `node_net_rise` | - | `node_network_loss` | **yes** |
| 20 | `node_network_loss` | node | `node_net_drop`, `node_net_rise` | - | `node_network_delay` | **yes** |

Emittable universe (75 atoms) was reconstructed from `pipeline/calibration/fault.py:37`, `pipeline/calibration/calibrated.py:270–277,355–414,468–476`, `pipeline/calibration/fingerprint.py:46–64`, `gama/core/evidence.py:26–38`, `pipeline/trace/structure.py:30`, and `data/aiops2025/taxonomy.py:75–76`.

## Implications for Step 2 (no code changed here)

All refinements below use documentation, code semantics and label-free audit only; they must be frozen in `PREREGISTRATION_V7.md` before any scoring.

- **Break the three exact duplicates** with discriminative `sup`/`con` roles grounded in published definitions:
  - `jvm-exception` vs `erroneous-code`: JVM exception needs a Java-service context / exception text (`msg_error` was dropped in I2 only because `entity_signals` does not emit it; `log_error_rise` from `_TEXT_FAMILIES` and `trace_err_origin` with exception status messages are available).
  - `network_loss` vs `network_corrupt`: distinguish retry/timeout (`msg_timeout`) from corrupted payload / gRPC internal errors where documented.
  - `node_network_delay` vs `node_network_loss`: distinguish propagated latency at hosted services from propagated errors/timeouts at hosted services (A5 already describes this in prose but the code omitted it).
- **Add discriminative evidence to the other three key-sharing pairs** (`cpu_stress`/`jvm-cpu-stress`, `jvm-latency`/`network_delay`, `pod_failure`/`pod_kill`) from documented manifestations, without inventing signals.
- **Fix the "18" miscount** in preregistration text and report the effective 17 fingerprint classes.
- **Audit `phrase()` collisions** against published fault descriptions (not ground truth) before deciding whether to change output phrasing; any change must be frozen before scoring.
- **Step 1b (needs Kaggle data, still label-free):** run `scripts/aiops2025_audit.py` and `scripts/aiops2025_run.py --check` to turn "emittable in vocabulary" into "actually observed per entity kind and signal", and measure false-alarm rates on pseudo-windows.

## Honest limits

This audit proves *structural* coverage and *structural* indistinguishability. It cannot measure how often each atom actually holds in the 400 cases, nor how ground-truth `fault_description` strings are spelled; those require the label-free `--check` run (data only) and the scorer (labels, at the very end).
