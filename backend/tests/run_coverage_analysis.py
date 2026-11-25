import os
import sys
import trace
import unittest
from pathlib import Path
import json

backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from app.config.settings import settings
settings.DATABASE_URL = "sqlite+aiosqlite:///:memory:"

def run_tests_with_coverage():
    target_dirs = [
        str(backend_dir / "app" / "services"),
        str(backend_dir / "app" / "routes")
    ]
    
    # Files to track
    tracked_files = []
    for d in target_dirs:
        for p in Path(d).glob("*.py"):
            if not p.name.startswith("__"):
                tracked_files.append(str(p.resolve()))

    tracer = trace.Trace(count=True, trace=False)

    def _execute_suites():
        loader = unittest.TestLoader()
        suite = unittest.TestSuite()
        
        # Load targeted test modules
        test_files = [
            "test_auth_service.py",
            "test_export_service.py",
            "test_citation_verifier.py",
            "test_validation.py",
            "test_rate_limiter_security.py",
            "test_reranker.py",
            "test_retriever_hybrid.py",
            "test_rag_evaluation.py",
            "test_phase7_security_hardening.py"
        ]
        tests_dir = backend_dir / "tests"
        for tf in test_files:
            file_path = tests_dir / tf
            if file_path.exists():
                mod_name = tf[:-3]
                try:
                    loaded = loader.loadTestsFromName(f"tests.{mod_name}")
                    suite.addTests(loaded)
                except Exception as e:
                    print(f"Skipping {tf}: {e}")
                    
        runner = unittest.TextTestRunner(verbosity=0)
        runner.run(suite)

    print("Running targeted tests under tracer...")
    tracer.runfunc(_execute_suites)
    results = tracer.results()

    coverage_summary = {}
    total_executable = 0
    total_executed = 0

    for file_path in tracked_files:
        p = Path(file_path)
        with open(file_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
        
        # Count executable lines (excluding comments, docstrings, blank lines)
        executable_lines = set()
        for idx, line in enumerate(lines, 1):
            s = line.strip()
            if s and not s.startswith("#") and not s.startswith('"""') and not s.startswith("'''"):
                executable_lines.add(idx)

        counts = results.counts
        executed_lines = set()
        for (f_name, line_no), count in counts.items():
            if Path(f_name).resolve() == p.resolve() and line_no in executable_lines and count > 0:
                executed_lines.add(line_no)

        num_exec = len(executable_lines)
        num_hit = len(executed_lines)
        pct = round((num_hit / max(1, num_exec)) * 100.0, 1)

        total_executable += num_exec
        total_executed += num_hit

        rel_name = p.relative_to(backend_dir)
        coverage_summary[str(rel_name)] = {
            "executable_lines": num_exec,
            "executed_lines": num_hit,
            "coverage_pct": pct
        }

    overall_pct = round((total_executed / max(1, total_executable)) * 100.0, 1)
    report = {
        "overall_coverage_pct": overall_pct,
        "total_executable_lines": total_executable,
        "total_executed_lines": total_executed,
        "files": coverage_summary
    }

    out_file = backend_dir.parent / "docs" / "coverage_summary.json"
    out_file.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Coverage Report generated: {overall_pct}% across services and routes.")
    for f, d in coverage_summary.items():
        print(f"  {f:40s}: {d['coverage_pct']}% ({d['executed_lines']}/{d['executable_lines']})")

if __name__ == "__main__":
    run_tests_with_coverage()
