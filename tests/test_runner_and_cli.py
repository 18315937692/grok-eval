"""End-to-end tests for suite runner, reporters, and CLI."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from grok_eval.cli import main
from grok_eval.reporter import (
    render_html_report,
    render_markdown_summary,
    render_terminal_table,
)
from grok_eval.runner import load_suite, run_suite

REPO_ROOT = Path(__file__).resolve().parents[1]


class TestRunnerAndCLI(unittest.TestCase):
    def test_run_example_suite_in_mock_mode(self) -> None:
        suite = load_suite(REPO_ROOT / "examples" / "coding_assistant.json")
        report = run_suite(suite, mock=True, workers=2)
        self.assertTrue(report.is_mock)
        self.assertEqual(len(report.summaries), 2)
        self.assertEqual(len(report.results), 10)
        self.assertGreater(report.overall_pass_rate, 0.7)

        table = render_terminal_table(report)
        self.assertIn("grok-3", table)
        self.assertIn("grok-3-mini", table)

        md = render_markdown_summary(report)
        self.assertIn("## Target Comparison", md)

        html_doc = render_html_report(report)
        self.assertIn("<!DOCTYPE html>", html_doc)
        self.assertIn("Grok Coding &amp; Structured Output Benchmark", html_doc)

    def test_cli_init_and_run_exports(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            suite_file = tmp / "starter.json"
            html_file = tmp / "report.html"
            md_file = tmp / "summary.md"
            json_file = tmp / "results.json"

            code_init = main(["init", "-o", str(suite_file)])
            self.assertEqual(code_init, 0)
            self.assertTrue(suite_file.exists())

            code_run = main(
                [
                    "run",
                    str(suite_file),
                    "--mock",
                    "--quiet",
                    "--html",
                    str(html_file),
                    "--md",
                    str(md_file),
                    "--json",
                    str(json_file),
                ]
            )
            self.assertEqual(code_run, 0)
            self.assertTrue(html_file.exists())
            self.assertTrue(md_file.exists())
            self.assertTrue(json_file.exists())

            data = json.loads(json_file.read_text(encoding="utf-8"))
            self.assertEqual(len(data["summaries"]), 2)
            self.assertEqual(len(data["results"]), 6)

    def test_cli_fail_under_gate(self) -> None:
        suite_path = REPO_ROOT / "examples" / "prompt_ab_test.json"
        # prompt-v1-baseline intentionally fails strict checks in mock mode, so overall < 1.0
        code = main(
            ["run", str(suite_path), "--mock", "--quiet", "--fail-under", "0.99"]
        )
        self.assertEqual(code, 1)

    def test_cli_models_command(self) -> None:
        self.assertEqual(main(["models"]), 0)


if __name__ == "__main__":
    unittest.main()
