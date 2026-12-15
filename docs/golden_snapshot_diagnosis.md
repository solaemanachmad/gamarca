# Golden snapshot: diagnosis and reproducibility fix (2026-12-15)

## Symptom

`tests/test_gama.py::test_suite` failed on the Windows/Python 3.13/NumPy 2.4.4 working PC while the
golden file was generated on the original runtime. `tests/test_calibrated.py` passed throughout.
All 66 configurations were examined; the mismatch split into two independent defects.

## Defect 1 — nondeterministic tie-break (3 of 66)

`gama/core/decide.py` sorted the posterior with `np.argsort(-post)` when the `typing` module was off.
NumPy's default quicksort does not promise a stable order for exact ties. In scenario `sc_node`
(`base`, `core,-typing`, `full,-typing`) the two leading hypotheses tie exactly
(`F034-cpuFullLoad` and `F012-cpuDeadLoop`, posterior gap `0.0`). The registered runtime returned
`F034` (general before special, as the module docstring specifies); NumPy 2.4.4 returned `F012`.

Fix: use `np.argsort(-post, kind="stable")` on every path. This restores the documented rule and
the golden prediction. After the fix, **0 of 66** configurations differ in entity, type,
confidence, chain or LLM-call count. The reported RCA100 arms use `core` (typing on), whose
predictions were already identical; the affected configurations are development/ablation
variants only.

## Defect 2 — hash was not self-verifying (34 of 66)

`golden.py::snapshot()` hashed the full snapshot (`entity`, `type`, `confidence`, `chain`,
`evidence`, `stats`, `trail`, `llm_calls`) but the golden file stored only a five-field summary plus
that single hash. When NumPy serialised the same binary64 values with different trailing digits
(e.g. `0.42012310902164907` vs `0.4201231090216491`), the hash changed while the stored summary
could not show which section moved. The test's own failure message reduced every such case to
the uninformative `(trail / stats differ)`.

Fix:
- `golden.py::canonical()` rounds floats to 12 significant digits before hashing (ints, strings
  and `None` pass through unchanged);
- `golden.py::component_hashes()` stores a separate hash per snapshot field;
- `regen()` writes the `parts` map, so a future mismatch names the exact section.

## Verification

- Golden regenerated once: 66/66 entries; **all 66 predictions and summaries byte-identical** to
  the previous golden file (entity, type, confidence, chain, LLM-call count). Only hash encoding
  and the new `parts` field changed.
- `test_gama` and `test_calibrated`: pass; stable across `PYTHONHASHSEED` 0, 1 and 42.
- No change to the frozen `d183d09` baseline, scorer, preregistrations or results tables.

## Test isolation defect (found while running the full suite)

`tests/test_aiops2025_run.py` and `tests/test_aiops2025_run_v2.py` set
`DATASET_PROFILE=aiops2025` at import time. Because `data/dataset_profile.py` reads that variable
once at import, any test module collected before the golden tests switched the RCA100 synthetic
scenarios to the AIOps2025 metric profile, producing false golden mismatches. Both tests actually
run their runners in subprocesses, so the variable was moved into those subprocess environments
(following the pattern already used by `tests/test_aiops2025.py`). After the fix the full suite is
**14 passed**, including the two suites that previously failed.

## Residual limit

The full RCA100 case data is not available on this Windows machine and the Mac is offline, so the
equivalence could not be re-run end-to-end on all 103 real cases here. The gate that is verified is
the 66 synthetic configurations plus the unchanged prediction summaries. This is recorded as a
limitation, not claimed as a fresh 206/206 real-case equivalence.
