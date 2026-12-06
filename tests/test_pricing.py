"""Unit tests for model pricing estimation."""

from __future__ import annotations

import unittest

from grok_eval.pricing import estimate_cost_usd, lookup_pricing


class TestPricing(unittest.TestCase):
    def test_prefix_resolution(self) -> None:
        p3 = lookup_pricing("grok-3-beta")
        self.assertIsNotNone(p3)
        assert p3 is not None
        self.assertEqual(p3.model_prefix, "grok-3")

        p_mini = lookup_pricing("grok-3-mini-latest")
        self.assertIsNotNone(p_mini)
        assert p_mini is not None
        self.assertEqual(p_mini.model_prefix, "grok-3-mini")

    def test_cost_calculation(self) -> None:
        # grok-3: $3/1M input, $15/1M output
        cost = estimate_cost_usd("grok-3", prompt_tokens=1_000_000, completion_tokens=1_000_000)
        self.assertAlmostEqual(cost, 18.0, places=5)

    def test_unknown_model_returns_zero(self) -> None:
        self.assertEqual(estimate_cost_usd("custom-local-llm", 500, 500), 0.0)


if __name__ == "__main__":
    unittest.main()
