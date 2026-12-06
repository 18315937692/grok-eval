# grok-eval

一个零第三方依赖的 Python 命令行小工具，用来给 xAI Grok（以及任意 OpenAI 兼容接口）做可复现的 Prompt 对比测试、延迟统计和成本估算。

[English README](README.md)

## 为什么要写这个工具

平时改 System Prompt 或者对比 `grok-3` 和 `grok-3-mini` 的时候，每次都手动把测试题复制进聊天框太麻烦了，改完之后也不知道 JSON 格式有没有退化、响应变快了还是变慢了、花了多少钱。

市面上的评测框架动辄装几十个依赖包，写几个简单测试都要配半天。`grok-eval` 只用 Python 标准库实现，装上就能跑，跑完直接出终端对比表和一个单文件交互式 HTML 报告，也可以直接接进 GitHub Actions 做回归检查。

## 主要功能

- 默认对接 xAI Grok API（`https://api.x.ai/v1`，读取 `XAI_API_KEY`），同时也支持自定义任意 OpenAI 兼容接口的 `base_url`。
- 支持一次并发对比多个模型，或者对比同一模型的不同 System Prompt 版本。
- 内置 10 种常用断言：`contains`、`contains_any`、`not_contains`、`regex`、`exact_match`、`json_valid`、`json_keys`、`min_chars`、`max_chars`、`latency_under_ms`。
- 自动统计通过率、平均延迟、P95 延迟、Token 用量和预估花费（USD）。
- 支持输出终端表格、单文件交互式 HTML 报告（可切换亮/暗色、按通过/失败筛选）、Markdown 摘要和原始 JSON。
- 自带 `--mock` 离线演示模式，不填 API Key 也能直接跑完整流程看报告。
- 支持 `--fail-under 0.85` 门禁参数，通过率低于设定值时返回非零退出码，方便接入 CI。

## 快速开始

```bash
git clone https://github.com/18315937692/grok-eval.git
cd grok-eval
pip install -e .

# 不填 API Key，先用 --mock 离线跑一遍看看效果
grok-eval run examples/coding_assistant.json --mock --html reports/demo.html --md reports/demo.md
```

终端输出示例：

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

### 连接真实 xAI Grok API

```powershell
# Windows PowerShell
$env:XAI_API_KEY = "你的_xAI_API_Key"
grok-eval run examples/coding_assistant.json --html reports/live.html
```

## 常用命令

- `grok-eval init`：在当前目录生成一份 `eval_suite.json` 模板。
- `grok-eval run examples/prompt_ab_test.json --mock`：体验同一模型两版 System Prompt 的 A/B 对比。
- `grok-eval models`：查看内置的模型参考单价表。

## 运行测试

```bash
python -m unittest discover -s tests -v
```

## 开源协议

MIT License，详见 [LICENSE](LICENSE)。
