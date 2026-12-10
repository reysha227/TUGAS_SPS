"""Run one or all P1-P8 analyses and record per-project status."""

from __future__ import annotations

import argparse
import importlib
import json
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))

project_module = importlib.import_module("enose_sps.projects")
PROJECTS = project_module.PROJECTS
run_project = project_module.run_project


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", choices=PROJECTS, help="run only one project (default: all)")
    parser.add_argument("--smoke", action="store_true", help="use a smaller real-data subset where practical")
    args = parser.parse_args()
    project_ids = [args.project] if args.project else list(PROJECTS)
    started = time.perf_counter()
    statuses = []
    for project_id in project_ids:
        print(f"[RUNNING] {project_id}", flush=True)
        project_started = time.perf_counter()
        try:
            metrics = run_project(project_id, smoke=args.smoke)
            status = {
                "project": project_id,
                "status": "PASS",
                "runtime_seconds": round(time.perf_counter() - project_started, 3),
                "metrics": metrics,
            }
            print(f"[PASS] {project_id} ({status['runtime_seconds']} s)", flush=True)
        except Exception as error:
            status = {
                "project": project_id,
                "status": "FAIL",
                "runtime_seconds": round(time.perf_counter() - project_started, 3),
                "error": f"{type(error).__name__}: {error}",
                "traceback": traceback.format_exc(),
            }
            print(f"[FAIL] {project_id}: {status['error']}", file=sys.stderr, flush=True)
        statuses.append(status)
    summary = {
        "command": "scripts/run_all.py",
        "smoke": args.smoke,
        "total_runtime_seconds": round(time.perf_counter() - started, 3),
        "projects": statuses,
    }
    summary_path = ROOT / "outputs" / "run_all_summary.json"
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    failed = [item["project"] for item in statuses if item["status"] != "PASS"]
    print(f"Summary: {summary_path}")
    print(f"Completed {len(statuses) - len(failed)}/{len(statuses)} project(s) in {summary['total_runtime_seconds']} s")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
