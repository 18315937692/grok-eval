"""Zero-dependency HTTP client for xAI Grok and OpenAI-compatible chat APIs."""

from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from typing import Any

from grok_eval.models import CompletionResponse, TargetConfig


class ApiClientError(RuntimeError):
    """Raised when an API call fails after retries."""


def _approx_tokens(text: str) -> int:
    return max(1, len(text) // 4)


def _mock_response(
    target: TargetConfig,
    prompt: str,
    system_prompt: str | None,
) -> CompletionResponse:
    """Deterministic offline simulator for zero-key demos and CI tests."""
    seed_input = f"{target.name}|{target.model}|{prompt}|{system_prompt or ''}"
    digest = hashlib.sha256(seed_input.encode("utf-8")).hexdigest()
    jitter_ms = int(digest[:2], 16)

    model_lower = target.model.lower()
    prompt_lower = prompt.lower()
    sys_lower = (system_prompt or "").lower()

    is_mini = "mini" in model_lower
    is_strict = "json" in prompt_lower or "json" in sys_lower

    if "sql" in prompt_lower or "select" in prompt_lower:
        content = (
            "SELECT user_id, COUNT(*) AS order_count\n"
            "FROM orders\n"
            "WHERE created_at >= CURRENT_DATE - INTERVAL '30 days'\n"
            "GROUP BY user_id\n"
            "ORDER BY order_count DESC\n"
            "LIMIT 5;"
        )
    elif is_strict and ("extract" in prompt_lower or "ticket" in prompt_lower or "bug" in prompt_lower):
        if is_mini and "strict" not in sys_lower:
            # Intentionally simulate a realistic subtle formatting slip on a weaker prompt
            content = '{"severity": "high", "component": "auth"}'
        else:
            content = json.dumps(
                {
                    "severity": "high",
                    "component": "auth",
                    "action": "Rotate expired OAuth token and retry",
                },
                ensure_ascii=False,
            )
    elif "python" in prompt_lower and ("fibonacci" in prompt_lower or "cache" in prompt_lower or "lru" in prompt_lower):
        content = (
            "```python\n"
            "from functools import lru_cache\n\n"
            "@lru_cache(maxsize=None)\n"
            "def fib(n: int) -> int:\n"
            "    if n < 0:\n"
            "        raise ValueError('n must be non-negative')\n"
            "    return n if n < 2 else fib(n - 1) + fib(n - 2)\n"
            "```"
        )
    elif "regex" in prompt_lower or "email" in prompt_lower:
        content = (
            "Use `^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}$` "
            "for practical email validation in form inputs."
        )
    elif "summarize" in prompt_lower or "tl;dr" in prompt_lower or "concise" in prompt_lower:
        if "one sentence" in sys_lower or "concise" in sys_lower:
            content = "Edge caching cuts p95 latency by 62% while reducing origin load."
        else:
            content = (
                "Edge caching significantly reduces p95 latency by roughly 62% and "
                "alleviates origin server load during peak traffic windows. "
                "Recommended next step: enable stale-while-revalidate headers."
            )
    else:
        content = (
            f"[mock:{target.model}] Completed prompt cleanly. "
            f"Key focus: {prompt.strip()[:80]}"
        )

    base_latency = 240.0 if is_mini else 520.0
    latency_ms = base_latency + (jitter_ms % 140)
    prompt_tokens = _approx_tokens((system_prompt or "") + "\n" + prompt) + 18
    completion_tokens = _approx_tokens(content) + 12

    return CompletionResponse(
        content=content,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=prompt_tokens + completion_tokens,
        latency_ms=latency_ms,
        raw_model=target.model,
        is_mock=True,
    )


def call_chat_completion(
    target: TargetConfig,
    prompt: str,
    system_prompt: str | None = None,
    *,
    mock: bool = False,
    retries: int = 2,
) -> CompletionResponse:
    """Call xAI Grok or OpenAI-compatible `/chat/completions` endpoint."""
    if mock:
        return _mock_response(target, prompt, system_prompt)

    api_key = os.environ.get(target.api_key_env, "").strip()
    if not api_key:
        raise ApiClientError(
            f"Missing API key in environment variable '{target.api_key_env}'. "
            f"Set {target.api_key_env} or run with --mock for offline demo mode."
        )

    url = f"{target.base_url}/chat/completions"
    messages: list[dict[str, str]] = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})

    payload: dict[str, Any] = {
        "model": target.model,
        "messages": messages,
        "temperature": target.temperature,
        "max_tokens": target.max_tokens,
    }
    body = json.dumps(payload).encode("utf-8")

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
        "User-Agent": "grok-eval/0.1.0",
    }
    headers.update(target.extra_headers)

    last_error: Exception | None = None
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, data=body, headers=headers, method="POST")
        start = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=target.timeout_s) as resp:
                raw_bytes = resp.read()
            latency_ms = (time.perf_counter() - start) * 1000.0
            parsed = json.loads(raw_bytes.decode("utf-8"))
            choices = parsed.get("choices") or []
            if not choices:
                raise ApiClientError("API response contained no choices.")
            message = choices[0].get("message") or {}
            content = str(message.get("content") or "")
            usage = parsed.get("usage") or {}
            prompt_tokens = int(usage.get("prompt_tokens", 0))
            completion_tokens = int(usage.get("completion_tokens", 0))
            total_tokens = int(
                usage.get("total_tokens", prompt_tokens + completion_tokens)
            )
            return CompletionResponse(
                content=content,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=total_tokens,
                latency_ms=latency_ms,
                raw_model=str(parsed.get("model") or target.model),
                is_mock=False,
            )
        except urllib.error.HTTPError as exc:
            err_body = ""
            try:
                err_body = exc.read().decode("utf-8", errors="replace")[:300]
            except Exception:
                pass
            last_error = ApiClientError(f"HTTP {exc.code}: {err_body or exc.reason}")
            # Retry only on 429 or 5xx transient errors.
            if exc.code not in (429, 500, 502, 503, 504) or attempt >= retries:
                break
            time.sleep(min(2.0 ** attempt, 4.0))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            last_error = ApiClientError(f"Request failed: {exc}")
            if attempt >= retries:
                break
            time.sleep(min(2.0 ** attempt, 4.0))

    raise last_error or ApiClientError("Unknown API client error.")
