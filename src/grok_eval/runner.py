"""Concurrent evaluation runner and metric aggregator."""

from __future__ import annotations

import json
import math
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from grok_eval.assertions import evaluate_all
from grok_eval.client import call_chat_completion
from grok_eval.models import (
    CaseRunResult,
    EvalSuite,
    SuiteRunReport,
    TargetConfig,
    TargetSummary,
    TestCase,
)
from grok_eval.pricing import estimate_cost_usd


def load_suite(path: str | Path) -> EvalSuite:
    """Load an evaluation suite definition from a JSON file."""
    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"Suite file not found: {file_path}")
    raw = json.loads(file_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("Suite JSON root must be an object.")
    return EvalSuite.from_dict(raw)


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    rank = (pct / 100.0) * (len(ordered) - 1)
    lower = math.floor(rank)
    upper = math.ceil(rank)
    if lower == upper:
        return ordered[lower]
    weight = rank - lower
    return ordered[lower] * (1.0 - weight) + ordered[upper] * weight


def _resolve_system_prompt(
    suite: EvalSuite,
    target: TargetConfig,
    case: TestCase,
) -> str | None:
    """Case-level > Target-level > Suite-level system prompt precedence."""
    if case.system_prompt is not None:
        return case.system_prompt
    if target.system_prompt is not None:
        return target.system_prompt
    return suite.default_system_prompt


def _run_single(
    suite: EvalSuite,
    target: TargetConfig,
    case: TestCase,
    mock: bool,
) -> CaseRunResult:
    system_prompt = _resolve_system_prompt(suite, target, case)
    try:
        resp = call_chat_completion(
            target=target,
            prompt=case.prompt,
            system_prompt=system_prompt,
            mock=mock,
        )
        assertion_results = evaluate_all(
            rules=case.assertions,
            output=resp.content,
            latency_ms=resp.latency_ms,
        )
        passed = all(a.passed for a in assertion_results)
        cost = estimate_cost_usd(
            model=resp.raw_model,
            prompt_tokens=resp.prompt_tokens,
            completion_tokens=resp.completion_tokens,
        )
        return CaseRunResult(
            target_name=target.name,
            model=target.model,
            case_id=case.id,
            prompt=case.prompt,
            system_prompt=system_prompt,
            output=resp.content,
            passed=passed,
            assertion_results=assertion_results,
            latency_ms=resp.latency_ms,
            prompt_tokens=resp.prompt_tokens,
            completion_tokens=resp.completion_tokens,
            total_tokens=resp.total_tokens,
            estimated_cost_usd=cost,
            error=None,
            tags=list(case.tags),
            is_mock=resp.is_mock,
        )
    except Exception as exc:
        return CaseRunResult(
            target_name=target.name,
            model=target.model,
            case_id=case.id,
            prompt=case.prompt,
            system_prompt=system_prompt,
            output="",
            passed=False,
            assertion_results=[],
            latency_ms=0.0,
            prompt_tokens=0,
            completion_tokens=0,
            total_tokens=0,
            estimated_cost_usd=0.0,
            error=str(exc),
            tags=list(case.tags),
            is_mock=mock,
        )


def _summarize_target(
    target: TargetConfig,
    results: list[CaseRunResult],
) -> TargetSummary:
    total = len(results)
    passed = sum(1 for r in results if r.passed)
    errors = sum(1 for r in results if r.error is not None)
    failed = total - passed
    latencies = [r.latency_ms for r in results if r.error is None]
    avg_latency = sum(latencies) / len(latencies) if latencies else 0.0
    p95_latency = _percentile(latencies, 95.0)
    return TargetSummary(
        target_name=target.name,
        model=target.model,
        total_cases=total,
        passed_cases=passed,
        failed_cases=failed,
        error_cases=errors,
        pass_rate=(passed / total) if total else 0.0,
        avg_latency_ms=avg_latency,
        p95_latency_ms=p95_latency,
        total_prompt_tokens=sum(r.prompt_tokens for r in results),
        total_completion_tokens=sum(r.completion_tokens for r in results),
        total_tokens=sum(r.total_tokens for r in results),
        total_cost_usd=sum(r.estimated_cost_usd for r in results),
    )


def run_suite(
    suite: EvalSuite,
    *,
    mock: bool = False,
    workers: int = 4,
    tag_filter: str | None = None,
    on_result: Callable[[CaseRunResult, int, int], None] | None = None,
) -> SuiteRunReport:
    """Execute all (target x case) pairs and return a structured report."""
    cases = suite.cases
    if tag_filter:
        wanted = tag_filter.strip().lower()
        cases = [c for c in cases if any(t.lower() == wanted for t in c.tags)]
        if not cases:
            raise ValueError(f"No test cases matched tag '{tag_filter}'.")

    tasks: list[tuple[int, TargetConfig, TestCase]] = []
    idx = 0
    for target in suite.targets:
        for case in cases:
            tasks.append((idx, target, case))
            idx += 1

    started_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    t0 = time.perf_counter()

    ordered_results: list[CaseRunResult | None] = [None] * len(tasks)
    max_workers = max(1, min(workers, len(tasks)))
    completed = 0

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_map = {
            executor.submit(_run_single, suite, target, case, mock): order_idx
            for order_idx, target, case in tasks
        }
        for future in as_completed(future_map):
            order_idx = future_map[future]
            result = future.result()
            ordered_results[order_idx] = result
            completed += 1
            if on_result:
                on_result(result, completed, len(tasks))

    final_results = [r for r in ordered_results if r is not None]
    duration_ms = (time.perf_counter() - t0) * 1000.0

    summaries = [
        _summarize_target(
            target,
            [r for r in final_results if r.target_name == target.name],
        )
        for target in suite.targets
    ]

    return SuiteRunReport(
        suite_name=suite.name,
        description=suite.description,
        started_at=started_at,
        duration_ms=duration_ms,
        is_mock=mock,
        summaries=summaries,
        results=final_results,
    )
