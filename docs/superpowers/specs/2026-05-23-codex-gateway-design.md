# codex-gateway 设计规范

## 概述

**codex-gateway** 是一个轻量级 Codex 模型网关，将 Responses API 透明转换为任意 Chat Completions 兼容后端，让 Codex 能直接使用 DeepSeek、GLM 等国产模型。

## 核心价值

- **格式转换**：将 Codex 的 Responses API 转换为各厂商的 Chat Completions API
- **透明代理**：Codex 无需感知后端差异，配置简单
- **模型切换**：Web UI 可视化管理，一键切换模型

## 架构

```
┌─────────────┐     Responses API      ┌─────────────────┐
│    Codex    │ ──────────────────────→│  codex-gateway  │
│ (Responses) │                         │                 │
└─────────────┘                         │  - converter   │
                                        │  - adapters    │
                                        │  - web UI      │
┌─────────────┐    Chat Completions     └────────┬────────┘
│ DeepSeek    │←───────────────────────────────┘
│ GLM         │
│ MiniMax     │
│ Ollama      │
└─────────────┘
```

## 技术栈

- **Python 3.10+** / FastAPI / uvicorn
- **httpx** — HTTP 客户端
- **Web UI** — 原生 HTML/JS，无框架依赖

## 目录结构

```
codex-gateway/
├── main.py                 # FastAPI 入口，端口 8899
├── config.py               # 配置管理（ModelConfig dataclass）
├── converter.py            # API 格式转换核心
├── adapters/               # 厂商适配器
│   ├── __init__.py         # 适配器基类和注册表
│   ├── base.py             # BaseAdapter 抽象类
│   ├── deepseek.py         # DeepSeek 适配器
│   ├── glm.py              # GLM 适配器
│   ├── minimax.py          # MiniMax 适配器
│   └── generic.py          # 通用 OpenAI 兼容适配器
├── web/
│   └── static/
│       └── index.html      # Web UI
├── tests/                  # 测试套件
│   ├── __init__.py
│   ├── test_converter.py   # 转换逻辑测试
│   ├── test_adapters.py   # 适配器测试
│   └── test_api.py         # API 端点测试
├── docs/
│   ├── README.md           # 英文文档
│   ├── README_zh.md        # 中文文档
│   └── SPEC.md             # 本设计文档
└── pyproject.toml          # 项目配置
```

## 功能列表

### 1. API 格式转换

**request_to_chat()**
- 将 Responses API 请求体转换为 Chat Completions 格式
- 处理 `instructions` → `system` 消息
- 处理 `input` → `messages` 转换
- 支持 function calls / tools 转换
- 支持 streaming 模式

**response_from_chat()**
- 将 Chat Completions 响应转换为 Responses API 格式
- 处理 `reasoning_content`（思考过程）
- 处理 tool_calls 回传

**stream_convert()**
- SSE 流式转换，支持 `response.created`、`response.output_text.delta` 等事件

### 2. 厂商适配器

每个适配器实现两个核心方法：

```python
class BaseAdapter:
    name: str                      # 适配器名称
    supported_models: tuple         # 支持的模型列表

    def apply_options(self, chat_body: dict, extra: dict, reasoning_effort: str | None)
    """在转换前修改 chat_body，注入厂商特定参数"""

    def process_response(self, chat_response: dict, show_reasoning: bool) -> dict
    """在转换后处理响应，如提取思考过程"""
```

**DeepSeekAdapter**
- 支持 `thinking` 和 `reasoning_effort` 参数
- 映射 Codex 的 `reasoning_effort` 到 DeepSeek 的格式

**GLMAdapter**
- 通用 passthrough，零特殊处理
- 支持任意模型名

**MiniMaxAdapter**
- 强制 `temperature >= 1.0`
- 注入 `reasoning_split: true`

**GenericAdapter**
- 通用 OpenAI 兼容适配器
- 用于 Ollama、LM Studio、Jan 等本地模型

### 3. 模型配置（Hybrid 模板方案）

**配置流程（三步完成）**

```
Step 1: 选择厂商类型
├─ 云服务：DeepSeek / GLM / MiniMax / OpenAI
├─ 本地模型：Ollama / LM Studio / Jan / 其他
└─ Custom：完全自定义

Step 2: 根据类型显示表单
├─ 云服务：预填 base_url + API Key + 模型名
├─ 本地模型：预填 localhost:端口 + API Key(可选) + 模型名
└─ Custom：所有参数均可填

Step 3: 确认保存
```

**预设配置**

| 类型 | 预填 base_url |
|------|---------------|
| DeepSeek | `https://api.deepseek.com/v1/chat/completions` |
| GLM | `https://open.bigmodel.cn/api/paas/v1/chat/completions` |
| MiniMax | `https://api.minimaxi.com/v1/text/chatcompletion_v2` |
| OpenAI | `https://api.openai.com/v1/chat/completions` |
| Ollama | `http://localhost:11434/v1/chat/completions` |
| LM Studio | `http://localhost:1234/v1/chat/completions` |
| Jan | `http://localhost:1337/v1/chat/completions` |

### 4. 模型管理

**ModelConfig 数据类**
```python
@dataclass
class ModelConfig:
    remark: str          # 显示名称，如 "DeepSeek V4"
    model: str           # API 模型名，如 "deepseek-v4-flash"
    api_url: str         # 后端地址，如 "https://api.deepseek.com/v1/chat/completions"
    api_key: str         # API Key
    provider: str        # 适配器类型：deepseek/glm/minimax/generic
    system_prompt: str   # 自定义系统提示词
    show_reasoning: bool # 是否显示思考过程
```

**配置文件**：`~/Documents/codex-gateway/models.json`

**API 端点**
| 端点 | 方法 | 说明 |
|------|------|------|
| `/` | GET | Web UI 主页 |
| `/api/models` | GET | 列出所有模型 |
| `/api/models` | POST | 添加模型 |
| `/api/models/{index}` | PUT | 更新模型 |
| `/api/models/{index}` | DELETE | 删除模型 |
| `/api/switch/{index}` | POST | 切换当前模型 |
| `/api/stats` | GET | 使用统计 |
| `/api/logs` | GET | 请求日志 |
| `/v1/responses` | POST | **核心代理端点** |
| `/health` | GET | 健康检查 |

### 5. Web UI

- 模型列表展示（名称、厂商、状态）
- 添加/编辑/删除模型（Hybrid 模板流程）
- 一键切换当前模型
- 请求统计（总请求数、token 消耗）
- 请求日志（时间、模型、状态）
- 预设模板快速配置

### 6. Codex 配置

Codex 配置示例：

```toml
model_provider = "custom"
model = "deepseek-v4-flash"
model_reasoning_effort = "high"
disable_response_storage = true

[model_providers.custom]
name = "custom"
wire_api = "responses"
requires_openai_auth = true
base_url = "http://127.0.0.1:8899/v1"
```

Codex 端使用任意占位 API Key，真实 Key 保存在 gateway 配置中。

## 测试覆盖

**test_converter.py**
- `test_request_to_chat_basic` — 基本格式转换
- `test_request_to_chat_with_instructions` — system prompt 处理
- `test_request_to_chat_with_tools` — function calls 转换
- `test_response_from_chat_basic` — 响应转换
- `test_response_from_chat_with_reasoning` — 思考过程处理
- `test_stream_convert` — 流式转换

**test_adapters.py**
- `test_deepseek_adapter` — DeepSeek 适配器
- `test_glm_adapter` — GLM 适配器
- `test_minimax_adapter` — MiniMax 适配器
- `test_generic_adapter` — 通用适配器

**test_api.py**
- `test_proxy_success` — 成功代理
- `test_proxy_no_model_selected` — 未选模型错误
- `test_model_crud` — 模型增删改查

## 文档

- **README.md** — 英文安装和使用说明
- **README_zh.md** — 中文安装和使用说明
- **SPEC.md** — 本设计文档

## 验收标准

1. Codex 能成功调用 DeepSeek、GLM 等第三方模型
2. Web UI 正常显示和切换模型
3. 流式响应正常工作
4. 测试覆盖率 > 80%
5. 中英双语文档完整
6. 代码可读性高，易于社区贡献

## 未来扩展

- 支持更多国产模型（如 通义千问、文心一言）
- 配置导入/导出功能
- 模型分组管理
- 使用量统计和报表