import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / "scripts" / "run_audit.py"


class CompactProfileTests(unittest.TestCase):
    def test_compact_runs_full_diagnostic_and_writes_one_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            target, output = base / "target", base / "report"
            target.mkdir()
            (target / "README.md").write_text("A small system with an objective and delivery contract.\n", encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(RUNNER), "audit", str(target), "--mode", "audit-only", "--profile", "compact", "--output", str(output)],
                capture_output=True, text=True, encoding="utf-8", timeout=60,
            )
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
            self.assertEqual([p.name for p in output.iterdir()], ["COMPACT_REPORT.json"])
            report = json.loads((output / "COMPACT_REPORT.json").read_text(encoding="utf-8"))
            self.assertEqual(report["execution_mode"], "audit-only")
            self.assertEqual(len(report["reliability_profile"]["dimensions"]), 8)
            self.assertFalse(report["analysis_phases"]["target_mutated"])
            validation = subprocess.run(
                [sys.executable, str(RUNNER), "validate", str(output)],
                capture_output=True, text=True, encoding="utf-8", timeout=30,
            )
            self.assertEqual(validation.returncode, 0, validation.stderr + validation.stdout)

    def test_compact_cannot_be_combined_with_mutating_or_propose_mode(self):
        result = subprocess.run(
            [sys.executable, str(RUNNER), "audit", str(ROOT), "--mode", "audit-and-propose", "--profile", "compact"],
            capture_output=True, text=True, encoding="utf-8", timeout=30,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("only with --mode audit-only", result.stderr)


if __name__ == "__main__":
    unittest.main()
