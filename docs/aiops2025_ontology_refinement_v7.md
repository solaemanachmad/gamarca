# AIOps2025 ontology refinement design (Step 2; Tier A+B implemented)

Base commit: `d1abe19` · Companion audit: `docs/aiops2025_coverage_audit.md`
Scope: **label-free design and implementation only.** Sources are `PREREGISTRATION_AIOPS2025.md` A5, `data/aiops2025/taxonomy.py` (`DEFINITIONS`, `FINGERPRINTS`), Chaos-Mesh action semantics cited there, and the frozen signal vocabulary in `pipeline/calibration/*.py` + `gama/core/belief.py`. **No ground truth, no model run, no score opened.**
Status (superseded by Step 1b — see "Step 1b outcome" at the end): the original Tier A+B implementation was applied and passed 6/6 structural tests, but Step 1b label-free coverage showed its discriminative atoms are absent for 4 of the 5 proposed separations. **Final V7 decision:** only B1 kept; A1, A2, A3, B2 collapsed to Tier C alongside C1; derived node signals and the `gama/core/evidence.py` gate removed. Final structural tests 6/6, full `pytest` 15/15, scorer files untouched. **Not yet evaluated on AIOps2025 — `PREREGISTRATION_V7.md` must be confirmed and frozen before scoring.**

## Why this is the right lever

`TA = 0.0925` on 400 cases is close to the uniform chance level of 1/20 = 0.05, and the audit found **no structurally impossible key atom** (0 `miss` of 75 emittable atoms). The bottleneck is *type indistinguishability*: 3 exact fingerprint duplicates make 3 of 20 types unreachable under `decide()`'s deterministic tie-break, and 6 pairs (12/20 types) share an identical key set. This is an ontology problem, not a Bayesian-engine problem — which is exactly what a portability claim needs to fix cleanly.

Mechanics that constrain any fix (`gama/core/belief.py:85–91, 101–104, 131–158`):
- Role precedence per atom is `K > U > C > M`; `U` (sup) has `THETA_U = 0.6`, `C` (con) has `ALPHA_C = 0.05`, background `ALPHA = 0.05`.
- Roles are applied only to observations at `e == h["entity"]`. **A discriminative atom must be emitted at the same entity level as the hypothesis** (node atoms for node types, service atoms for service types). This is why A5's prose for `node_network_delay` / `node_network_loss` ("latency / errors of hosted services") was *not* implemented by putting it in `sup`.
- `Model.testable()` keeps a hypothesis iff at least one key atom is observed; `q = 1 - (1 - THETA_K)^(1/n_keys)`.
- Recommendations therefore prefer **asymmetric `sup`** (evidence in favour) over `con` (hard exclusion, 12× penalty per atom), with `con` reserved for cases where the A5 prose states an explicit contradiction. Where harder exclusion is proposed, it is marked as a *sensitivity arm*, not the primary rule.

All candidate atoms below were verified against the emittable universe (74 static atoms + 1 dynamic `omsg_*` family from `fingerprints(m)` when `m.trace` is on).

## Tier A — Implement directly (grounded in A5 prose or an explicit code omission)

### A1. `node_network_delay` vs `node_network_loss` — exact duplicate, code omitted A5 support

A5 lines 109–110 specify `sup` = "latency of hosted services (propagated)" vs "errors of hosted services (propagated)", but `taxonomy.py:44–45` has `sup=[]` for both. Because hosted-service symptoms live at a different entity, `sup` alone cannot express this; add two **derived node-level signals** in the AIOps profile (label-free, computed from the case's `memberships`/`hosts`):

| Derived signal (node entity) | Definition (label-free) |
|---|---|
| `node_prop_latency` | Holds when ≥ 2 hosted services have `svc_latency_rise` holding in the window |
| `node_prop_error` | Holds when ≥ 2 hosted services have `svc_error_rise` or `msg_timeout` holding in the window |

Then:
- `node_network_delay`: `key=["node_net_drop","node_net_rise"]`, `sup=["node_prop_latency"]`, `con=["node_cpu_rise"]`
- `node_network_loss`: `key=["node_net_drop","node_net_rise"]`, `sup=["node_prop_error"]`, `con=["node_cpu_rise"]`

Sensitivity arm (not primary): add the opposite derived signal as `con`. Threshold `≥ 2` is fixed here **before** any data check; Step 1b may verify observability but must not tune it.

### A2. `pod_failure` vs `pod_kill` — shared key, A5 already grounded the split

A5 lines 97–98 give `pod_kill` support `svc_restart_rise` (a killed pod restarts), while `pod_failure` is "unavailable for a period" with no restart. `taxonomy.py:28–30` did not make this discriminative.

- `pod_failure`: `key=["svc_request_drop","msg_refused"]`, `sup=["trace_err_origin","http503","svc_net_drop"]`, `con=["svc_cpu_rise","svc_restart_rise","ev_restart"]`
- `pod_kill`: `key=["svc_request_drop","msg_refused"]`, `sup=["trace_err_origin","svc_restart_rise","ev_restart"]`, `con=[]`

`svc_restart_rise` and `ev_restart` are both emittable. `con` on `pod_failure` is grounded in A5's definition (restart contradicts pure unavailability), but if Step 1b shows restart events are absent for most cases, demote it to `may` on `pod_kill` and remove from `con` — **before** scoring.

### A3. `cpu_stress` vs `jvm-cpu-stress` — shared key, A5 already grounded the split

A5 line 93 gives `jvm-cpu-stress` support `msg_gc`; `DEFINITIONS` says CPU stress inside the JVM. Java-GC activity is observable through `msg_gc`, `log_gc_rise`, `svc_gc_rise` (all emittable).

- `cpu_stress`: `key=["svc_cpu_rise"]`, `sup=["svc_latency_rise"]`, `con=["svc_request_rise"]`
- `jvm-cpu-stress`: `key=["svc_cpu_rise"]`, `sup=["svc_latency_rise","msg_gc","log_gc_rise","svc_gc_rise"]`, `con=["svc_request_rise"]`

No `con` on `cpu_stress` (GC can occur incidentally); separation comes from `sup` asymmetry alone. If Step 1b shows no GC signal ever co-occurs with `svc_cpu_rise`, this pair is unseparable in practice (see Tier C).

## Tier B — Weak grounding, primary = conservative `sup` asymmetry

### B1. `jvm-latency` vs `network_delay`

`DEFINITIONS`: `jvm-latency` = method latency "without a resource rise"; `network_delay` = network latency with "calls and responses become slow", and A5 gives `msg_timeout` as support.

- `jvm-latency`: `key=["svc_latency_rise"]`, `sup=["trace_slow_origin"]`, `con=["svc_cpu_rise"]`
- `network_delay`: `key=["svc_latency_rise"]`, `sup=["trace_slow_origin","msg_timeout","log_timeout_rise","svc_net_drop"]`, `con=["svc_cpu_rise"]`

Sensitivity arm: add `["msg_timeout","log_timeout_rise"]` to `jvm-latency`'s `con` (hard exclusion of timeouts from JVM-only method latency). The primary rule keeps only `sup` asymmetry.

### B2. `jvm-exception` vs `erroneous-code` — exact duplicate

`DEFINITIONS`: `jvm-exception` = injected Java exception (JVMChaos); `erroneous-code` = faulty code / injected HTTP faults returning 5xx. Exception-bearing text is observable via `msg_npe`, `log_npe_rise`, `log_error_rise` (`msg_error` is unavailable per I2; `log_error_rise` is emitted by `_calibrate()` over `_TEXT_FAMILIES`).

- `jvm-exception`: `key=["svc_error_rise","http5xx"]`, `sup=["error_spans","trace_err_origin","msg_npe","log_npe_rise","log_error_rise"]`, `con=[]`
- `erroneous-code`: `key=["svc_error_rise","http5xx"]`, `sup=["error_spans","trace_err_origin","http5xx"]`, `con=[]`

Note `erroneous-code` is also `FALLBACK["service"]`, so keeping its key broad preserves the fallback path. Sensitivity arm: `con=["log_npe_rise"]` on `erroneous-code`.

## Tier C — Do not fabricate separation

### C1. `network_loss` vs `network_corrupt` — exact duplicate

Both Chaos-Mesh NetworkChaos actions manifest as timeouts, retries and errors on calls; A5 line 112–114 already declares this pair unseparable by the telemetry. **No discriminative atom is asserted here.** Options to decide after Step 1b (before scoring):
1. Keep both labels as an explicit equivalence class `{network_loss, network_corrupt}` with deterministic order tie-break, and report the resulting TA ceiling (at most ~half of these cases can be correct by construction); or
2. Only if Step 1b shows a genuinely distinct, documented atom (e.g. corrupted-payload / gRPC INTERNAL signature that never appears for loss), promote to Tier B with that atom frozen in V7.

Fabricating a `con` between two indistinguishable fault injections would be tuning against an assumed answer key and is explicitly disallowed.

## Output phrasing and the "18 vs 20" count

- **Keep `phrase()` unchanged.** The three substring collisions (`"cpu stress" ⊂ "jvm cpu stress"`, `"network delay" ⊂ "node network delay"`, `"network loss" ⊂ "node network loss"`) bias TA asymmetrically in favour of specific predictions. Changing `phrase()` to game the keyword matcher would be score-driven; instead document the collision as a known TA limitation in V7 and the paper.
- **Fix the prose count** `18 → 20` in `PREREGISTRATION_V7.md` (and any manuscript text derived from it), and report the effective distinct fingerprint classes: **17 at `d1abe19`**, up to **20 after Tier A+B** (or 19 if C1 is collapsed into one equivalence class).

## Offline structural check of this design (already run, no code changed)

Applying Tier A + B in memory to `d1abe19` yields **19 distinct fingerprint classes out of 20 types**; the sole remaining exact duplicate is the deliberately declared equivalence class `network_loss == network_corrupt` (Tier C). All six key-sharing pairs now have ≥ 2 discriminative `sup`/`con` atoms per side except C1 (0 atoms). Derived atoms `node_prop_latency` and `node_prop_error` are the only two signals not in the static emittable universe; they are specified as AIOps-profile derivations in A1 and must be emitted by the profile before the structural test #4 passes.

## Structural acceptance tests (offline, label-free, no Kaggle data)

Implemented in `tests/test_aiops2025_ontology.py` (subprocess with `DATASET_PROFILE=aiops2025`, `PYTHONHASHSEED=0`) and passing 6/6; require all to pass before V7 registration:
1. `len(FINGERPRINTS) == 20` and `set(DEFINITIONS) == set(FINGERPRINTS)`.
2. No exact duplicate after set-normalising `(key, sup, may, con)`: every fingerprint class is unique.
3. No two types share an identical `key` set unless their `(sup, con)` differ in ≥ 1 atom.
4. Every atom in every `key`/`sup`/`may`/`con` belongs to the emittable universe (computed from the same reconstruction as the audit), i.e. no dead atoms.
5. Each of the 20 types is *reachable*: on the full observation vector over the emittable universe where its own key+sup atoms hold and all other atoms are absent, it wins `decide()` under `DATASET_PROFILE=aiops2025`. If C1 remains an equivalence class, codify the expected unreachable member explicitly instead of leaving a silent tie-break. (Implemented: 19/20 reachable; `network_corrupt` resolves to `network_loss` as declared.)
6. `tests/test_gama.py` golden snapshot stays 66/66 (RCA100 profile unaffected) and full `pytest` stays green. (Verified: 15/15 passed.)

## Freeze checklist for `PREREGISTRATION_V7.md`

Before any of these changes is evaluated on AIOps2025, V7 must record: base commit, scorer SHA (`scripts/aiops2025_score.py`), the exact Tier A/B/C decisions above, derived-signal thresholds, arm list (`GAMA` frozen baseline, `GAMA` + refined ontology, `GAMA` + ontology + background calibration, `GAMA` + LLM Groq, `EVIDENCE_LLM` Groq), primary paired test with Holm correction, TA-ceiling disclosure for C1, and the rule **no atom, role, or constant changes after scoring is opened**.

## Honest limits

This design is grounded in published definitions and code semantics, not in per-case data. Step 1b (`scripts/aiops2025_audit.py` + `scripts/aiops2025_run.py --check`, both label-free, needs the Kaggle release) is still required to confirm that the proposed atoms actually occur often enough to separate the pairs; where they do not, the Tier C collapse is the honest outcome rather than a weakened `con`.

## Step 1b outcome and final V7 decisions (label-free, before scoring)

Kaggle run `run_f2274204-867b-469f-a471-f267c3c4ccc2` completed on 30 chronologically first cases (sorted by `(start, uuid)`), `groundtruth.jsonl` never opened. Output: `results/aiops2025/v7_check/AIOPS_V7_CHECK_obs_coverage.csv` (SHA `49d669ae...`), `PROGRESS.txt` (SHA `3f1984b6...`), `AIOPS_V7_CHECK_all.zip` (SHA `5ed8508a...`).

| Tier | Pair | Proposed discriminative atoms | Observed (cases / pairs) | Final |
|---|---|---|---|---|
| A1 | `node_network_delay` / `node_network_loss` | `node_prop_latency`, `node_prop_error` | 10/18, **0/0** | **Tier C** — derived node signals and `evidence.py` gate removed |
| A2 | `pod_failure` / `pod_kill` | `svc_restart_rise`, `ev_restart` | **0/0**, **0/0** | **Tier C** — no restart `sup`/`con` fabricated |
| A3 | `cpu_stress` / `jvm-cpu-stress` | `msg_gc`, `log_gc_rise`, `svc_gc_rise` | **0/0**, **0/0**, **0/0** | **Tier C** — GC atoms removed from `jvm-cpu-stress` |
| B1 | `jvm-latency` / `network_delay` | `msg_timeout`, `svc_net_drop`, `log_timeout_rise`, (`trace_slow_origin` shared) | **7/21**, **18/96**, 0/0, 21/21 | **Keep** — `network_delay.sup = [trace_slow_origin, msg_timeout, svc_net_drop]` |
| B2 | `jvm-exception` / `erroneous-code` | `msg_npe`, `log_npe_rise`, `log_error_rise` | **0/0**, **0/0**, **0/0** | **Tier C** — revert to base `d1abe19` |
| C1 | `network_loss` / `network_corrupt` | declared equivalence | n/a | **Tier C** (unchanged) |

Consequences: 5 declared Tier C equivalence classes → **15 distinct fingerprint classes** out of 20 types; full-vector `decide()` reachability **14/20** (4 Tier C partners resolve to their first member; `pod_failure`/`pod_kill` are shadowed by `target_port_misconfig`, a pre-existing property of `d1abe19` documented rather than tuned away). `gama/core/evidence.py` is reverted to `d1abe19`, so the only model change relative to base is B1. Final structural tests: 6/6; full `pytest -q`: 15/15; golden regression: 66/66. All decisions are recorded in `PREREGISTRATION_V7.md`; **no scoring has been opened**.
