# grok-eval

[![CI](https://github.com/18315937692/grok-eval/actions/workflows/ci.yml/badge.svg)](https://github.com/18315937692/grok-eval/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776ab.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

A small, zero-dependency Python CLI for running repeatable prompt checks across xAI Grok models and any OpenAI-compatible endpoint.

[简体中文说明 (README_ZH.md)](README_ZH.md)

## Why I built this

Whenever I tweak a system prompt or compare `grok-3` against `grok-3-mini`, I got tired of pasting the same test cases into a chat box and guessing whether JSON formatting, latency, or token spend actually improved.

Existing eval frameworks pulled in dozens of packages and required config boilerplate just to run five prompts. `grok-eval` uses only the Python standard library so you can drop it into a repo or CI workflow and get a pass/fail table plus a self-contained HTML report.

## What it does

- Targets xAI Grok (`https://api.x.ai/v1`, `XAI_API_KEY`) out of the box, and works with any OpenAI-compatible `base_url`.
- Runs multiple models or prompt variants in parallel against a JSON test suite.
- Checks outputs with 10 deterministic assertions (`contains`, `contains_any`, `not_contains`, `regex`, `exact_match`, `json_valid`, `json_keys`, `min_chars`, `max_chars`, `latency_under_ms`).
- Reports pass rate, average / p95 latency, token counts, and estimated USD cost.
- Exports a terminal table, a single-file interactive HTML report, a Markdown summary for PRs, and raw JSON.
- Includes `--mock` mode so anyone can test the CLI and inspect reports without an API key.
- Supports `--fail-under <ratio>` to fail CI when pass rate drops.

## Quick start

```bash
git clone https://github.com/18315937692/grok-eval.git
cd grok-eval
pip install -e .

# Try it offline without an API key
grok-eval run examples/coding_assistant.json --mock --html reports/demo.html --md reports/demo.md
```

Sample terminal output:

```text
Summary: Grok Coding & Structured Output Benchmark (MOCK)
+-------------+-------------+-----------+--------+-------------+-------------+--------+-----------+
| Target      | Model       | Pass Rate | Passed | Avg Latency | P95 Latency | Tokens | Est. Cost |
+-------------+-------------+-----------+--------+-------------+-------------+--------+-----------+
| grok-3      | grok-3      |    100.0% |    5/5 |       582ms |       635ms |    545 |  $0.00420 |
| grok-3-mini | grok-3-mini |    100.0% |    5/5 |       278ms |       329ms |    545 |  $0.00021 |
+-------------+-------------+-----------+--------+-------------+-------------+--------+-----------+
Overall Pass Rate: 100.0% | Total Wall Time: 2ms
```

## Running against the live Grok API

```bash
# Linux / macOS
export XAI_API_KEY="xai-your-key"

# Windows PowerShell
$env:XAI_API_KEY = "xai-your-key"

grok-eval run examples/coding_assistant.json --html reports/live.html
```

To compare two system prompts on the same model:

```bash
grok-eval run examples/prompt_ab_test.json --mock
```

## CLI reference

```bash
grok-eval init [-o eval_suite.json]          # Create a starter JSON suite
grok-eval run <suite.json> [options]         # Run benchmarks
grok-eval models                             # Print built-in reference pricing
grok-eval --version                          # Show version
```

Common `run` options:

| Flag | Purpose |
| :--- | :--- |
| `--mock` | Run with the deterministic offline simulator (no API key needed). |
| `--workers N` | Thread pool size for concurrent calls (default: `4`). |
| `--tag NAME` | Filter cases by tag (for example, `--tag json`). |
| `--html PATH` | Write a standalone interactive HTML dashboard. |
| `--md PATH` | Write a Markdown table suitable for GitHub issues or PRs. |
| `--json PATH` | Write full structured run data. |
| `--fail-under R` | Exit with code `1` if overall pass rate is below `R` (0.0 to 1.0). |
| `-q, --quiet` | Skip per-case progress lines. |

## Assertion types

| Type | Example `value` | Behavior |
| :--- | :--- | :--- |
| `contains` | `"GROUP BY"` | Substring check (`case_sensitive: false` by default). |
| `contains_any` | `["python", "rust"]` | Passes if any listed keyword appears. |
| `not_contains` | `"TODO"` | Fails if substring appears. |
| `regex` | `"\\b\\d{3}-\\d{4}\\b"` | Regular expression search. |
| `exact_match` | `"OK"` | Trimmed response equals expected text. |
| `json_valid` | *(omitted)* | Parses response (or fenced ```` ```json ```` block) as valid JSON. |
| `json_keys` | `["severity", "action"]` | Verifies required top-level keys exist in JSON object. |
| `min_chars` / `max_chars` | `200` | Character length bounds. |
| `latency_under_ms` | `3000` | Fails if request latency exceeds limit. |

## Development and tests

```bash
python -m unittest discover -s tests -v
```

## License

MIT. See [LICENSE](LICENSE).
