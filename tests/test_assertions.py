"""Unit tests for deterministic assertion evaluators."""

from __future__ import annotations

import unittest

from grok_eval.assertions import evaluate_all, evaluate_assertion
from grok_eval.models import AssertionRule


class TestAssertions(unittest.TestCase):
    def test_contains_and_not_contains(self) -> None:
        r_pass = evaluate_assertion(
            AssertionRule(type="contains", value="grok"), "Hello Grok 3", 100.0
        )
        self.assertTrue(r_pass.passed)

        r_case_fail = evaluate_assertion(
            AssertionRule(type="contains", value="grok", case_sensitive=True),
            "Hello Grok 3",
            100.0,
        )
        self.assertFalse(r_case_fail.passed)

        r_forbid = evaluate_assertion(
            AssertionRule(type="not_contains", value="error"),
            "All systems operational",
            100.0,
        )
        self.assertTrue(r_forbid.passed)

    def test_contains_any_and_regex(self) -> None:
        r_any = evaluate_assertion(
            AssertionRule(type="contains_any", value=["python", "rust"]),
            "Built with Python 3.12",
            50.0,
        )
        self.assertTrue(r_any.passed)

        r_regex = evaluate_assertion(
            AssertionRule(type="regex", value=r"\b\d{3}-\d{4}\b"),
            "Call 555-1234 today",
            50.0,
        )
        self.assertTrue(r_regex.passed)

    def test_json_valid_and_keys_including_fenced_blocks(self) -> None:
        fenced = '```json\n{"severity": "high", "component": "auth"}\n```'
        self.assertTrue(
            evaluate_assertion(AssertionRule(type="json_valid"), fenced, 10.0).passed
        )
        self.assertTrue(
            evaluate_assertion(
                AssertionRule(type="json_keys", value=["severity", "component"]),
                fenced,
                10.0,
            ).passed
        )
        missing = evaluate_assertion(
            AssertionRule(type="json_keys", value=["severity", "action"]),
            fenced,
            10.0,
        )
        self.assertFalse(missing.passed)
        self.assertIn("action", missing.message)

    def test_length_and_latency_checks(self) -> None:
        rules = [
            AssertionRule(type="min_chars", value=5),
            AssertionRule(type="max_chars", value=20),
            AssertionRule(type="latency_under_ms", value=300),
        ]
        results = evaluate_all(rules, "concise ok", 180.0)
        self.assertTrue(all(r.passed for r in results))

        slow = evaluate_assertion(
            AssertionRule(type="latency_under_ms", value=100), "ok", 250.0
        )
        self.assertFalse(slow.passed)

    def test_unknown_assertion_fails_gracefully(self) -> None:
        res = evaluate_assertion(AssertionRule(type="does_not_exist"), "abc", 10.0)
        self.assertFalse(res.passed)
        self.assertIn("Unsupported", res.message)


if __name__ == "__main__":
    unittest.main()
