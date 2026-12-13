# Core v2 exploratory-status and held-out evaluation plan

## Status

The frozen AIOps2025 Core run (`d183d093e73ec88d30c91f34a79ab6913a63c471`) and its registered scorer remain the only confirmatory result. Every Core v2 AIOps2025 run prepared on this branch is **exploratory** because:

- the 400-case output audit was label-free, but the observed structural defects were discovered on AIOps2025 outputs;
- no AIOps2025 label was used for fitting, yet any later comparison against those labels can only be interpreted post hoc;
- the proposed variants were selected from literature and code audit, not from a preregistered hypothesis.

No preregistration file was edited. This document does not replace or amend `PREREGISTRATION_AIOPS2025.md`.

## Development evidence already used

1. Synthetic label-free unit fixtures in `tests/test_core_v2.py` (hierarchy, joint ranking, fusion, temporal order, output separation).
2. Synthetic end-to-end runner test in `tests/test_aiops2025_run_v2.py` (fresh run, manifest, checkpoint, SHA, ZIP, diagnostic CSV columns).
3. Existing frozen-runner and registered-scorer tests remain green.

## Independent development data (planned before any conclusion)

Use RCAEval (Pham et al., WWW 2025; arXiv:2412.17015), not AIOps2025 labels:

- **RE2** (270 cases; metrics, logs, traces; CPU/MEM/DISK/SOCKET/DELAY/LOSS across Online Boutique, Sock Shop, Train Ticket) for interface development and sanity checks of hierarchy, joint output, and modality support.
- The official RCAEval harness (`AC@1`, `AC@3`, `Avg@5`, runtime) for all comparisons; do not write a new scorer.
- Use only the public dataset's own labels inside this independent benchmark. Never copy those labels into GAMARCA training/config code.

## Independent held-out evaluation (planned)

Held-out set: RCAEval **RE3** (90 code-level cases with metrics/logs/traces) plus a leave-one-system-out split over Online Boutique / Sock Shop / Train Ticket in RE2. Config selection and constants are frozen before opening held-out outcomes; no AIOps2025 score may be used to revise them.

Adoption rule, fixed before evaluation:

- A v2 variant is adopted only if its held-out `Avg@5` paired-bootstrap 95% CI lower bound is > 0 against the frozen core and its per-system `Avg@5` degradation is no more than 0.02.
- If the rule is not met, v2 remains an exploratory branch and the frozen `d183d09` core is retained.
- AIOps2025 exploratory scores may be reported alongside, but never used as the adoption criterion.

## Safety constraints for Kaggle runs

- CPU only; no GPU, TPU, LLM, paid API, or external model.
- One run per authorized account; no duplicate target names or output names.
- Pin the pushed branch commit SHA; notebooks check out that exact SHA.
- Dataset `achmadsolaeman/aiops2025`; verified accessible to five accounts; `septiyorini` remains denied and is excluded without bypass.
- Each run writes CSV, JSONL, manifest, log, SHA-256 sidecars, checkpoint, and ZIP.
- Submit only through the Pluxa approval workflow; after approval, verify Jobs registration once and stop without polling.
