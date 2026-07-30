# Provider 支持矩阵

## 预置厂商

| Provider | 默认 API Base | 专用适配器 | 特殊处理 |
|---|---|---|---|
| `deepseek` | `https://api.deepseek.com` | ✅ DeepSeekAdapter | `thinking` 参数注入；`reasoning_effort` 映射（minimal/low/medium/high→high，xhigh/max→max）；`user`→`user_id`；额外字段直传 |
| `minimax` | `https://api.minimaxi.com/v1` | ✅ MiniMaxAdapter | `temperature=0` 修正为 `1.0`；注入 `reasoning_split=true`；system 内容合并进首条 user 消息 |
| `glm` | `https://open.bigmodel.cn/api/paas/v4` | ✅ GLMAdapter | passthrough |
| `kimi` | `https://api.moonshot.cn/v1` | Generic | passthrough |
| `mimo` | `https://api.xiaomimimo.com/v1` | Generic | passthrough |
| `qwen` | `https://dashscope.aliyuncs.com/compatible-mode/v1` | Generic | passthrough |
| `doubao` | `https://ark.cn-beijing.volces.com/api/v3` | Generic | passthrough |
| `ernie` | `https://qianfan.baidubce.com/v2` | Generic | passthrough |
| `hunyuan` | `https://api.hunyuan.cloud.tencent.com/v1` | Generic | passthrough |
| `siliconflow` | `https://api.siliconflow.cn/v1` | Generic | passthrough |
| `ollama` | `http://localhost:11434/v1/chat/completions` | Generic | 免 API Key |
| `lmstudio` | `http://localhost:1234/v1/chat/completions` | Generic | 免 API Key |
| `jan` | `http://localhost:1337/v1/chat/completions` | Generic | 免 API Key |
| `generic` | （自填） | Generic | 任意 OpenAI 兼容端点 |

## Responses API 字段支持

| Responses 字段 | 转换行为 |
|---|---|
| `instructions` | → system 消息（MiniMax 合并进 user） |
| `input`（字符串/消息数组） | → `messages` |
| `input` 内 `function_call` / `function_call_output` | → assistant `tool_calls` / `tool` 消息 |
| `developer` 角色 | → system 内容 |
| `stream` / `temperature` / `top_p` / `frequency_penalty` / `presence_penalty` / `stop` / `response_format` / `tool_choice` / `parallel_tool_calls` / `stream_options` | 原样透传 |
| `max_output_tokens` / `max_completion_tokens` | → `max_tokens` |
| `tools`（function 类型） | → Chat `tools`；`web_search`、`code_interpreter` 等托管工具**跳过** |
| `reasoning_effort` / `model_reasoning_effort` | 交由适配器映射（目前 DeepSeek 有映射） |
| 多模态输入（图片等） | ❌ 未支持，仅提取文本 part |

## 流式转换事件

后端 Chat SSE → Responses SSE 事件序列：
`response.created` → `response.output_text.delta`* → `response.output_text.done` → `response.content_part.done` → `response.output_item.done`* → `response.completed` → `[DONE]`

- 流尾若包含 `usage` chunk，`response.completed` 会携带真实 `usage`（`input_tokens`/`output_tokens`/`total_tokens`），统计报表使用真实值；否则回退估算并在日志标注。
- `reasoning_content` / `reasoning_details` 在 `show_reasoning=true` 时以 `> 💭 ` 前缀输出。

## 新增厂商指引

1. 在 `codex_gateway/adapters/` 新建 `<name>.py`，继承 `BaseAdapter`，按需覆盖 `apply_options` / `process_response` / `process_chunk`，调用 `register_adapter("<name>", XxxAdapter)`。
2. 在 `adapters/__init__.py` 导入该模块。
3. 在 `config.PROVIDER_PRESETS` 与 `PROVIDER_HINTS` 添加预设与识别关键词。
4. 前端无需改动（providers 数据来自后端）。
