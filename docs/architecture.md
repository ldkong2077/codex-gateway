# 架构说明

## 分层与调用链

```
Codex 客户端 (Responses API)
        │
        ▼
main.py ── FastAPI 应用
  ├── 鉴权中间件（Bearer token / X-Codex-Gateway-Token）
  ├── 安全响应头中间件
  ├── /            → 静态 Web UI（index.html / styles.css / app.js，白名单服务）
  ├── /api/*       → 模型管理、统计、日志、导入导出（Pydantic 校验，见 schemas.py）
  └── /v1/responses → 代理核心
        │
        ▼
converter.py ── 协议转换
  ├── request_to_chat()    Responses 请求 → Chat Completions 请求
  ├── response_from_chat() Chat 响应 → Responses 响应（非流式）
  └── stream_convert()     Chat SSE 流 → Responses SSE 流（含流尾 usage 解析）
        │
        ▼
adapters/ ── 厂商适配器（注册表模式）
  ├── BaseAdapter.apply_options()    请求前注入厂商特定参数
  ├── BaseAdapter.process_response() 非流式响应归一化
  └── BaseAdapter.process_chunk()    流式 delta 归一化（与非流式对称）
        │
        ▼
config.py ── 持久化与全局状态
  ├── models.json   模型配置（原子写入 + 0600 权限，损坏时自动备份 .corrupt.*.bak）
  ├── stats.json    统计计数（每次请求原子写入）
  └── logs.jsonl    请求日志（JSONL 追加，超 512KB 裁剪为最近 100 条）
```

## 关键设计决策

1. **适配器注册表**：`adapters/base.py` 维护 `_ADAPTERS` 注册表，各适配器模块导入时自注册；未注册的 provider 回落到 `GenericAdapter`（passthrough）。新增厂商只需新建一个文件并 `register_adapter()`。

2. **provider 推断收敛于单一函数**：`config.infer_provider(model, api_url, provider)`，显式 provider 优先，其次按 `PROVIDER_HINTS` 关键词匹配 model/api_url，兜底 `generic`。

3. **流式 token 用量**：优先解析后端流尾的 `usage` chunk（OpenAI 兼容格式）；后端未提供时回退为 `chunk*20/30` 估算并在日志中标注 `estimated`。

4. **单进程假设**：统计与日志的内存态假定 uvicorn 单 worker 运行。多 worker 时 `stats.json` 为最后写入者覆盖，`logs.jsonl` 追加写基本安全。如需多进程一致性，应引入 SQLite 或外部存储。

5. **HTTP 连接复用**：`_http_client()` 在 `app.state` 缓存单例 `httpx.AsyncClient`，超时/TLS/HTTP2 均可经环境变量配置，应用关闭时通过 lifespan 释放。

6. **前端零硬编码 providers**：Web UI 的厂商列表、默认 API 地址、模型建议全部来自 `/api/models` 返回的 `providers` 字段（源头是 `config.PROVIDER_PRESETS`），后端改动自动同步到前端。
