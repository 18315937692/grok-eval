"""Core data models for grok-eval."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class AssertionRule:
    """Single deterministic check applied to a model response."""

    type: str
    value: Any = None
    case_sensitive: bool = False
    description: str = ""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AssertionRule":
        if "type" not in data:
            raise ValueError("Assertion rule must define a 'type' field.")
        return cls(
            type=str(data["type"]).strip().lower(),
            value=data.get("value"),
            case_sensitive=bool(data.get("case_sensitive", False)),
            description=str(data.get("description", "")),
        )


@dataclass
class TestCase:
    """A single prompt evaluation case."""

    id: str
    prompt: str
    system_prompt: str | None = None
    assertions: list[AssertionRule] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any], index: int) -> "TestCase":
        if "prompt" not in data:
            raise ValueError(f"Case #{index + 1} is missing required 'prompt' field.")
        case_id = str(data.get("id") or f"case-{index + 1:02d}")
        raw_assertions = data.get("assertions") or []
        assertions = [AssertionRule.from_dict(item) for item in raw_assertions]
        return cls(
            id=case_id,
            prompt=str(data["prompt"]),
            system_prompt=data.get("system_prompt"),
            assertions=assertions,
            tags=[str(t) for t in (data.get("tags") or [])],
            metadata=dict(data.get("metadata") or {}),
        )


@dataclass
class TargetConfig:
    """A model + prompt variant configuration to benchmark."""

    name: str
    model: str
    provider: str = "xai"
    base_url: str = "https://api.x.ai/v1"
    api_key_env: str = "XAI_API_KEY"
    system_prompt: str | None = None
    temperature: float = 0.2
    max_tokens: int = 1024
    timeout_s: float = 60.0
    extra_headers: dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any], index: int) -> "TargetConfig":
        if "model" not in data:
            raise ValueError(f"Target #{index + 1} is missing required 'model' field.")
        model = str(data["model"])
        provider = str(data.get("provider", "xai")).lower()
        default_url = (
            "https://api.x.ai/v1"
            if provider == "xai"
            else "https://api.openai.com/v1"
        )
        default_key_env = "XAI_API_KEY" if provider == "xai" else "OPENAI_API_KEY"
        return cls(
            name=str(data.get("name") or model),
            model=model,
            provider=provider,
            base_url=str(data.get("base_url") or default_url).rstrip("/"),
            api_key_env=str(data.get("api_key_env") or default_key_env),
            system_prompt=data.get("system_prompt"),
            temperature=float(data.get("temperature", 0.2)),
            max_tokens=int(data.get("max_tokens", 1024)),
            timeout_s=float(data.get("timeout_s", 60.0)),
            extra_headers={
                str(k): str(v) for k, v in (data.get("extra_headers") or {}).items()
            },
        )


@dataclass
class EvalSuite:
    """Top-level evaluation suite loaded from JSON."""

    name: str
    description: str
    targets: list[TargetConfig]
    cases: list[TestCase]
    default_system_prompt: str | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "EvalSuite":
        raw_targets = data.get("targets") or []
        raw_cases = data.get("cases") or []
        if not raw_targets:
            raise ValueError("Evaluation suite must contain at least one target.")
        if not raw_cases:
            raise ValueError("Evaluation suite must contain at least one test case.")
        return cls(
            name=str(data.get("name") or "Untitled Grok Eval Suite"),
            description=str(data.get("description") or ""),
            targets=[
                TargetConfig.from_dict(item, idx) for idx, item in enumerate(raw_targets)
            ],
            cases=[TestCase.from_dict(item, idx) for idx, item in enumerate(raw_cases)],
            default_system_prompt=data.get("default_system_prompt"),
        )


@dataclass
class AssertionResult:
    """Outcome of evaluating a single assertion rule."""

    rule_type: str
    passed: bool
    message: str
    expected: Any = None


@dataclass
class CompletionResponse:
    """Normalized LLM completion output."""

    content: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    latency_ms: float
    raw_model: str
    is_mock: bool = False


@dataclass
class CaseRunResult:
    """Result of executing one test case against one target."""

    target_name: str
    model: str
    case_id: str
    prompt: str
    system_prompt: str | None
    output: str
    passed: bool
    assertion_results: list[AssertionResult]
    latency_ms: float
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    estimated_cost_usd: float
    error: str | None = None
    tags: list[str] = field(default_factory=list)
    is_mock: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "target_name": self.target_name,
            "model": self.model,
            "case_id": self.case_id,
            "prompt": self.prompt,
            "system_prompt": self.system_prompt,
            "output": self.output,
            "passed": self.passed,
            "assertions": [
                {
                    "type": a.rule_type,
                    "passed": a.passed,
                    "message": a.message,
                    "expected": a.expected,
                }
                for a in self.assertion_results
            ],
            "latency_ms": round(self.latency_ms, 2),
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.total_tokens,
            "estimated_cost_usd": round(self.estimated_cost_usd, 6),
            "error": self.error,
            "tags": self.tags,
            "is_mock": self.is_mock,
        }


@dataclass
class TargetSummary:
    """Aggregated metrics for a single target across all test cases."""

    target_name: str
    model: str
    total_cases: int
    passed_cases: int
    failed_cases: int
    error_cases: int
    pass_rate: float
    avg_latency_ms: float
    p95_latency_ms: float
    total_prompt_tokens: int
    total_completion_tokens: int
    total_tokens: int
    total_cost_usd: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "target_name": self.target_name,
            "model": self.model,
            "total_cases": self.total_cases,
            "passed_cases": self.passed_cases,
            "failed_cases": self.failed_cases,
            "error_cases": self.error_cases,
            "pass_rate": round(self.pass_rate, 4),
            "avg_latency_ms": round(self.avg_latency_ms, 2),
            "p95_latency_ms": round(self.p95_latency_ms, 2),
            "total_prompt_tokens": self.total_prompt_tokens,
            "total_completion_tokens": self.total_completion_tokens,
            "total_tokens": self.total_tokens,
            "total_cost_usd": round(self.total_cost_usd, 6),
        }


@dataclass
class SuiteRunReport:
    """Complete execution report for a suite."""

    suite_name: str
    description: str
    started_at: str
    duration_ms: float
    is_mock: bool
    summaries: list[TargetSummary]
    results: list[CaseRunResult]

    @property
    def overall_pass_rate(self) -> float:
        if not self.results:
            return 0.0
        passed = sum(1 for r in self.results if r.passed)
        return passed / len(self.results)

    def to_dict(self) -> dict[str, Any]:
        return {
            "suite_name": self.suite_name,
            "description": self.description,
            "started_at": self.started_at,
            "duration_ms": round(self.duration_ms, 2),
            "is_mock": self.is_mock,
            "overall_pass_rate": round(self.overall_pass_rate, 4),
            "summaries": [s.to_dict() for s in self.summaries],
            "results": [r.to_dict() for r in self.results],
        }
