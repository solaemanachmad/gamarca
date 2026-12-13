#!/usr/bin/env python3
"""Core v2 runner wrapper: identical I/O to aiops2025_run.py, with AIOPS_CORE_V2_CONFIG applied.

The frozen runner, core, and scorer are untouched. Set AIOPS_CORE_V2_CONFIG to a path under
config/core_v2 and call this script with the same arguments as scripts/aiops2025_run.py. No LLM arm.
"""
import os
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)

from scripts import aiops2025_run as base  # noqa: E402


def worker_case_v2(task_item):
    spec, data_dir, all_windows, is_check, arm_name, mod_spec, need_llm, model_key = task_item
    if need_llm or arm_name != "gama":
        raise SystemExit("Core v2 supports only the CPU GAMA Core arm; no LLM/GPU/paid API")
    cfg_path = os.environ.get("AIOPS_CORE_V2_CONFIG", "")
    if not cfg_path:
        raise SystemExit("AIOPS_CORE_V2_CONFIG is required for aiops2025_run_v2.py")
    if not os.path.isabs(cfg_path):
        cfg_path = os.path.join(REPO, cfg_path)
    from gama.core_v2.run_v2 import load_config, run_case_v2
    from gama.core_v2.fusion import modality_support
    from gama.core_v2.output import diagnostic_row
    cfg = load_config(cfg_path)
    t0 = time.time()
    try:
        from adapters.aiops2025 import Release as Rel, AIOpsCase as Case
        rel_obj = base._REL or Rel(data_dir)
        case = Case(rel_obj, spec, all_windows=all_windows)
        cov = case.coverage()
        from gama.config import Modules
        m_obj = Modules.parse("core")
        if is_check:
            chks = base.check(case, m_obj)
            row = {"case_id": spec["uuid"], **{k: (base.json.dumps(v) if isinstance(v, dict) else v)
                                                   for k, v in cov.items()},
                   "wall_s": round(time.time() - t0, 1)}
            return spec["uuid"], row, None, chks, cov, None, round(time.time() - t0, 1)
        r = run_case_v2(case, None, cfg)
        ans = base.answer(case, r)
        v2 = r.retrieval_stats["_v2"]
        trace = r.retrieval_stats.get("_trace", {})
        extra = diagnostic_row(spec["uuid"], r, v2["hierarchy"], v2["joint_candidates"],
                               v2["modality_support"], cfg)
        clean_row = {
            "case_id": spec["uuid"],
            "component": ans["component"],
            "fault_type": r.predicted_fault_type,
            "confidence": round(r.confidence, 4),
            "reason": ans["reason"],
            "n_steps": len(ans["reasoning_trace"]),
            "n_metrics": cov.get("n_metrics", 0),
            "n_logs": cov.get("n_logs", 0),
            "n_traces": cov.get("n_traces", 0),
            "load_time_s": cov.get("load_total_s", 0.0),
            "pipeline_time_s": r.retrieval_stats.get("total_pipeline_time_s", 0.0),
            "wall_s": round(time.time() - t0, 1),
            "peak_rss_mb": base._peak_mb(),
            **extra,
        }
        return spec["uuid"], clean_row, ans, [], cov, None, round(time.time() - t0, 1)
    except Exception as exc:
        traceback.print_exc()
        err_msg = repr(exc)[:300]
        err_row = {"case_id": spec["uuid"], "error": err_msg, "wall_s": round(time.time() - t0, 1),
                   "peak_rss_mb": base._peak_mb()}
        return spec["uuid"], err_row, None, [], {}, err_msg, round(time.time() - t0, 1)


base.worker_case = worker_case_v2

if __name__ == "__main__":
    sys.exit(base.main())
