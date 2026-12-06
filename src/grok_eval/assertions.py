"""Deterministic assertion evaluators for LLM responses."""

from __future__ import annotations

import json
import re
from typing import Any

from grok_eval.models import AssertionResult, AssertionRule


def _extract_json_candidate(text: str) -> str:
    """Extract raw JSON even if wrapped in a ```json ... ``` fenced block."""
    stripped = text.strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", stripped, re.IGNORECASE)
    if fence_match:
        return fence_match.group(1).strip()
    return stripped


def evaluate_assertion(
    rule: AssertionRule,
    output: str,
    latency_ms: float,
) -> AssertionResult:
    """Evaluate a single assertion rule against model output and latency."""
    rule_type = rule.type
    text = output or ""

    if rule_type == "contains":
        expected = str(rule.value or "")
        haystack = text if rule.case_sensitive else text.lower()
        needle = expected if rule.case_sensitive else expected.lower()
        passed = needle in haystack
        msg = (
            f"Contains '{expected}'"
            if passed
            else f"Expected output to contain '{expected}'"
        )
        return AssertionResult(rule_type, passed, msg, expected)

    if rule_type == "contains_any":
        candidates = [str(v) for v in (rule.value or [])]
        haystack = text if rule.case_sensitive else text.lower()
        matched = [
            c
            for c in candidates
            if (c if rule.case_sensitive else c.lower()) in haystack
        ]
        passed = bool(matched)
        msg = (
            f"Matched keyword '{matched[0]}'"
            if passed
            else f"Expected output to contain any of {candidates}"
        )
        return AssertionResult(rule_type, passed, msg, candidates)

    if rule_type == "not_contains":
        forbidden = str(rule.value or "")
        haystack = text if rule.case_sensitive else text.lower()
        needle = forbidden if rule.case_sensitive else forbidden.lower()
        passed = needle not in haystack
        msg = (
            f"Does not contain '{forbidden}'"
            if passed
            else f"Forbidden substring '{forbidden}' found in output"
        )
        return AssertionResult(rule_type, passed, msg, forbidden)

    if rule_type == "regex":
        pattern = str(rule.value or "")
        flags = 0 if rule.case_sensitive else re.IGNORECASE
        passed = re.search(pattern, text, flags=flags) is not None
        msg = (
            f"Matched regex /{pattern}/"
            if passed
            else f"Output did not match regex /{pattern}/"
        )
        return AssertionResult(rule_type, passed, msg, pattern)

    if rule_type == "exact_match":
        expected = str(rule.value or "")
        lhs = text.strip() if rule.case_sensitive else text.strip().lower()
        rhs = expected.strip() if rule.case_sensitive else expected.strip().lower()
        passed = lhs == rhs
        msg = (
            "Exact match succeeded"
            if passed
            else f"Expected exact output '{expected.strip()}'"
        )
        return AssertionResult(rule_type, passed, msg, expected)

    if rule_type == "json_valid":
        candidate = _extract_json_candidate(text)
        try:
            json.loads(candidate)
            return AssertionResult(rule_type, True, "Valid JSON output", True)
        except json.JSONDecodeError as exc:
            return AssertionResult(
                rule_type, False, f"Invalid JSON: {exc.msg}", True
            )

    if rule_type == "json_keys":
        required_keys = [str(k) for k in (rule.value or [])]
        candidate = _extract_json_candidate(text)
        try:
            parsed: Any = json.loads(candidate)
        except json.JSONDecodeError as exc:
            return AssertionResult(
                rule_type, False, f"Invalid JSON ({exc.msg})", required_keys
            )
        if not isinstance(parsed, dict):
            return AssertionResult(
                rule_type,
                False,
                f"Expected JSON object, got {type(parsed).__name__}",
                required_keys,
            )
        missing = [k for k in required_keys if k not in parsed]
        passed = not missing
        msg = (
            f"All required JSON keys present: {required_keys}"
            if passed
            else f"Missing JSON keys: {missing}"
        )
        return AssertionResult(rule_type, passed, msg, required_keys)

    if rule_type == "max_chars":
        limit = int(rule.value)
        length = len(text)
        passed = length <= limit
        msg = (
            f"Length {length} <= {limit} chars"
            if passed
            else f"Length {length} exceeded max_chars limit ({limit})"
        )
        return AssertionResult(rule_type, passed, msg, limit)

    if rule_type == "min_chars":
        limit = int(rule.value)
        length = len(text)
        passed = length >= limit
        msg = (
            f"Length {length} >= {limit} chars"
            if passed
            else f"Length {length} below min_chars limit ({limit})"
        )
        return AssertionResult(rule_type, passed, msg, limit)

    if rule_type == "latency_under_ms":
        limit = float(rule.value)
        passed = latency_ms <= limit
        msg = (
            f"Latency {latency_ms:.0f}ms <= {limit:.0f}ms"
            if passed
            else f"Latency {latency_ms:.0f}ms exceeded {limit:.0f}ms"
        )
        return AssertionResult(rule_type, passed, msg, limit)

    return AssertionResult(
        rule_type=rule_type,
        passed=False,
        message=f"Unsupported assertion type: '{rule_type}'",
        expected=rule.value,
    )


def evaluate_all(
    rules: list[AssertionRule],
    output: str,
    latency_ms: float,
) -> list[AssertionResult]:
    """Run all assertion rules and return their results."""
    return [evaluate_assertion(rule, output, latency_ms) for rule in rules]
