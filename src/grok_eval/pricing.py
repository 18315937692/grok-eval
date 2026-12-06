"""Reference token pricing table for xAI Grok and common compatible models.

Prices are USD per 1,000,000 tokens (input, output) for estimation purposes.
Check https://docs.x.ai/docs/models for the latest official billing rates.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ModelPricing:
    model_prefix: str
    input_per_million_usd: float
    output_per_million_usd: float
    notes: str = ""


# Ordered from most specific prefix to more general prefix.
MODEL_PRICING_TABLE: list[ModelPricing] = [
    ModelPricing("grok-4", 3.00, 15.00, "xAI flagship reasoning model"),
    ModelPricing("grok-3-mini-fast", 0.60, 4.00, "xAI fast lightweight reasoning"),
    ModelPricing("grok-3-mini", 0.30, 0.50, "xAI cost-efficient reasoning"),
    ModelPricing("grok-3-fast", 5.00, 25.00, "xAI low-latency Grok 3"),
    ModelPricing("grok-3", 3.00, 15.00, "xAI general flagship"),
    ModelPricing("grok-2-vision", 2.00, 10.00, "xAI multimodal vision"),
    ModelPricing("grok-2", 2.00, 10.00, "xAI Grok 2 text"),
    ModelPricing("gpt-4o-mini", 0.15, 0.60, "OpenAI compatible reference"),
    ModelPricing("gpt-4o", 2.50, 10.00, "OpenAI compatible reference"),
]


def lookup_pricing(model: str) -> ModelPricing | None:
    """Find best matching pricing entry for a model name."""
    normalized = model.strip().lower()
    for entry in MODEL_PRICING_TABLE:
        if normalized == entry.model_prefix or normalized.startswith(
            entry.model_prefix + "-"
        ):
            return entry
    for entry in MODEL_PRICING_TABLE:
        if entry.model_prefix in normalized:
            return entry
    return None


def estimate_cost_usd(
    model: str,
    prompt_tokens: int,
    completion_tokens: int,
) -> float:
    """Estimate request cost in USD based on token counts."""
    pricing = lookup_pricing(model)
    if pricing is None:
        return 0.0
    input_cost = (max(prompt_tokens, 0) / 1_000_000.0) * pricing.input_per_million_usd
    output_cost = (
        max(completion_tokens, 0) / 1_000_000.0
    ) * pricing.output_per_million_usd
    return input_cost + output_cost
