"""Command-line interface for grok-eval."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from grok_eval import __version__
from grok_eval.pricing import MODEL_PRICING_TABLE
from grok_eval.reporter import (
    render_html_report,
    render_markdown_summary,
    render_terminal_table,
)
from grok_eval.runner import load_suite, run_suite

STARTER_SUITE = {
    "name": "Grok Prompt Regression Suite",
    "description": "Starter benchmark comparing grok-3 and grok-3-mini on coding, JSON extraction, and SQL tasks.",
    "default_system_prompt": "You are a concise, accurate software engineering assistant.",
    "targets": [
        {
            "name": "grok-3",
            "model": "grok-3",
            "provider": "xai",
            "temperature": 0.1,
        },
        {
            "name": "grok-3-mini",
            "model": "grok-3-mini",
            "provider": "xai",
            "temperature": 0.1,
        },
    ],
    "cases": [
        {
            "id": "sql-top-users",
            "tags": ["sql"],
            "prompt": "Write a SQL query to return the top 5 user_ids by order count in the last 30 days from table `orders`.",
            "assertions": [
                {"type": "contains", "value": "SELECT"},
                {"type": "contains", "value": "GROUP BY"},
                {"type": "contains", "value": "LIMIT 5"},
            ],
        },
        {
            "id": "json-ticket-triage",
            "tags": ["json"],
            "prompt": "Extract a strict JSON object with keys severity, component, and action for this bug ticket: OAuth token expired in auth service causing 401.",
            "assertions": [
                {"type": "json_valid"},
                {"type": "json_keys", "value": ["severity", "component", "action"]},
            ],
        },
        {
            "id": "python-lru-fib",
            "tags": ["python"],
            "prompt": "Write a Python Fibonacci function using functools.lru_cache with negative input validation.",
            "assertions": [
                {"type": "contains", "value": "lru_cache"},
                {"type": "contains", "value": "ValueError"},
                {"type": "max_chars", "value": 600},
            ],
        },
    ],
}


def _cmd_init(args: argparse.Namespace) -> int:
    output_path = Path(args.output)
    if output_path.exists() and not args.force:
        print(
            f"[ERROR] File already exists: {output_path}. Use --force to overwrite.",
            file=sys.stderr,
        )
        return 1
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(STARTER_SUITE, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"[OK] Created starter suite at {output_path}")
    print(f"     Try offline demo: grok-eval run {output_path} --mock --html report.html")
    return 0


def _cmd_models(_args: argparse.Namespace) -> int:
    print("Built-in Reference Pricing Table (USD / 1M tokens):")
    print(f"{'Model Prefix':<20} {'Input ($)':>10} {'Output ($)':>11}  Notes")
    print("-" * 72)
    for item in MODEL_PRICING_TABLE:
        print(
            f"{item.model_prefix:<20} {item.input_per_million_usd:>10.2f} "
            f"{item.output_per_million_usd:>11.2f}  {item.notes}"
        )
    return 0


def _cmd_run(args: argparse.Namespace) -> int:
    try:
        suite = load_suite(args.suite)
    except (FileNotFoundError, ValueError, json.JSONDecodeError) as exc:
        print(f"[ERROR] Failed to load suite: {exc}", file=sys.stderr)
        return 2

    mode_label = "MOCK (offline demo)" if args.mock else "LIVE API"
    print(f"Running suite: {suite.name} [{mode_label}]")

    def _progress(result, done: int, total: int) -> None:
        if args.quiet:
            return
        status = "PASS" if result.passed else ("ERR " if result.error else "FAIL")
        print(
            f"  [{done:>2}/{total:<2}] {status} | {result.target_name:<18} | "
            f"{result.case_id:<20} | {result.latency_ms:>6.0f}ms"
        )

    try:
        report = run_suite(
            suite,
            mock=args.mock,
            workers=args.workers,
            tag_filter=args.tag,
            on_result=_progress,
        )
    except ValueError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 2

    print()
    print(render_terminal_table(report))

    if args.html:
        html_path = Path(args.html)
        html_path.parent.mkdir(parents=True, exist_ok=True)
        html_path.write_text(render_html_report(report), encoding="utf-8")
        print(f"\n[OK] HTML report saved to: {html_path}")

    if args.md:
        md_path = Path(args.md)
        md_path.parent.mkdir(parents=True, exist_ok=True)
        md_path.write_text(render_markdown_summary(report), encoding="utf-8")
        print(f"[OK] Markdown summary saved to: {md_path}")

    if args.json:
        json_path = Path(args.json)
        json_path.parent.mkdir(parents=True, exist_ok=True)
        json_path.write_text(
            json.dumps(report.to_dict(), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        print(f"[OK] JSON results saved to: {json_path}")

    if args.fail_under is not None:
        if report.overall_pass_rate < args.fail_under:
            print(
                f"\n[GATE FAILED] Overall pass rate {report.overall_pass_rate * 100:.1f}% "
                f"is below --fail-under {args.fail_under * 100:.1f}%.",
                file=sys.stderr,
            )
            return 1

    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="grok-eval",
        description="Zero-dependency CLI for benchmarking prompts across xAI Grok and OpenAI-compatible LLMs.",
    )
    parser.add_argument(
        "-V", "--version", action="version", version=f"grok-eval {__version__}"
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    run_p = subparsers.add_parser("run", help="Run a JSON evaluation suite")
    run_p.add_argument("suite", help="Path to evaluation suite JSON file")
    run_p.add_argument(
        "--mock",
        action="store_true",
        help="Run with built-in deterministic offline simulator (no API key needed)",
    )
    run_p.add_argument(
        "--workers",
        type=int,
        default=4,
        help="Max concurrent requests (default: 4)",
    )
    run_p.add_argument(
        "--tag",
        default=None,
        help="Only run cases matching a specific tag",
    )
    run_p.add_argument("--html", default=None, help="Output path for interactive HTML report")
    run_p.add_argument("--md", default=None, help="Output path for Markdown summary")
    run_p.add_argument("--json", default=None, help="Output path for raw JSON results")
    run_p.add_argument(
        "--fail-under",
        type=float,
        default=None,
        help="Exit with code 1 if overall pass rate (0.0-1.0) is below threshold",
    )
    run_p.add_argument(
        "-q", "--quiet", action="store_true", help="Hide per-case progress lines"
    )
    run_p.set_defaults(func=_cmd_run)

    init_p = subparsers.add_parser("init", help="Generate a starter eval_suite.json")
    init_p.add_argument(
        "-o",
        "--output",
        default="eval_suite.json",
        help="Destination path (default: eval_suite.json)",
    )
    init_p.add_argument(
        "-f", "--force", action="store_true", help="Overwrite if file already exists"
    )
    init_p.set_defaults(func=_cmd_init)

    models_p = subparsers.add_parser(
        "models", help="Show built-in Grok & compatible model pricing table"
    )
    models_p.set_defaults(func=_cmd_models)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))
