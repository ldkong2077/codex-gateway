# API 中转站设计文档

## 目的

本地 HTTP 代理，将 Codex 发出的 Responses API 格式请求转换为 Chat Completions API 格式，转发到任意兼容 OpenAI Chat Completions 的后端，并反向转换响应。

## 数据流

```
Codex → POST /v1/responses → 中转站(127.0.0.1:8899) → POST /v1/chat/completions → 真实后端
```

## CLI 交互

启动后显示模型列表主页面：

```
===== API 中转站 =====

已保存的模型:
  1. claude
  2. doubao
  3. deepseek

请输入序号选择模型，或输入 'a' 添加新模型: 
```

### 添加新模型

```
请输入显示名称（备注）: claude
请输入 API 地址: https://api.example.com/v1/chat/completions
请输入模型名称（API 用）: claude-sonnet-4-6
请输入 API Key: sk-xxxxxxxx

✓ 模型已保存！
```

### 选择模型后

```
✓ 中转站已启动！
  Codex/ccswitch 请使用: http://127.0.0.1:8899/v1/responses
  当前模型: deepseek-v3
```

## 项目结构

```
zhongzhuan/
├── main.py           # CLI 菜单 + FastAPI 路由 + 启动
├── converter.py      # Responses API ↔ Chat Completions 格式互转
├── config.py         # 配置管理
├── models.json       # 模型配置持久化存储
└── requirements.txt  # fastapi, uvicorn, httpx
```

## 模型存储格式 (models.json)

```json
{
  "models": [
    {
      "remark": "claude",
      "model": "claude-sonnet-4-6",
      "api_url": "https://api.example.com/v1/chat/completions",
      "api_key": "sk-xxxxxxxx"
    }
  ]
}
```

## 格式转换映射

### 请求：Responses API → Chat Completions

| Responses API 字段 | Chat Completions 字段 | 处理 |
|---|---|---|
| `model` | `model` | 透传 |
| `instructions` | `messages[0]` | 转为 system role 消息 |
| `input` | `messages` | 重构消息数组结构 |
| `stream` | `stream` | 透传 |
| `tools` | `tools` | 字段名调整 |
| `temperature` | `temperature` | 透传 |
| `top_p` | `top_p` | 透传 |
| `max_output_tokens` | `max_tokens` | 字段名映射 |

### 响应：Chat Completions → Responses API

| Chat Completions 字段 | Responses API 字段 | 处理 |
|---|---|---|
| `choices[0].message.content` | `output[]` | 重构为 output 数组 |
| `choices[0].finish_reason` | `status` | 状态映射 |
| `usage` | `usage` | 透传（结构兼容） |
| `model` | `model` | 透传 |

### 流式响应

- Chat Completions SSE: `data: {"choices":[{"delta":{"content":"..."}}]}\n\n`
- Responses API SSE: 不同的 event 类型结构
- 需要逐块转换并转发

## 错误处理

- 后端不可达 → 502 Bad Gateway
- 后端返回错误 → 透传错误信息，转换为 Responses API 错误格式
- 请求格式错误 → 400 Bad Request

## 端口

默认 `8899`。
