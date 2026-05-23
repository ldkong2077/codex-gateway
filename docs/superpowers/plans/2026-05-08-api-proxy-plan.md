# API 中转站实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 构建本地 HTTP 代理，将 Codex 的 Responses API 请求转为 Chat Completions API 请求并反向转换响应。

**Architecture:** 单进程 FastAPI 服务。CLI 管理模型配置（存 JSON 文件），服务器提供 `/v1/responses` 端点，内部用 httpx 异步转发。

**Tech Stack:** Python 3, FastAPI, uvicorn, httpx

---

### Task 1: 创建项目骨架和依赖

**Files:**
- Create: `requirements.txt`

- [ ] **Step 1: 写 requirements.txt**

```txt
fastapi==0.115.6
uvicorn==0.34.0
httpx==0.28.1
```

- [ ] **Step 2: 安装依赖**

```bash
pip install -r requirements.txt
```

Expected: 三个包安装成功，无报错。

---

### Task 2: 实现 config.py - 模型配置管理

**Files:**
- Create: `config.py`

- [ ] **Step 1: 写 config.py**

```python
import json
import os
from dataclasses import dataclass, asdict
from typing import Optional

CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models.json")
DEFAULT_PORT = 8899


@dataclass
class ModelConfig:
    remark: str      # 显示名称
    model: str       # API 用的模型名
    api_url: str     # 后端 Chat Completions 地址
    api_key: str     # API Key


def load_models() -> list[ModelConfig]:
    if not os.path.exists(CONFIG_FILE):
        return []
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return [ModelConfig(**m) for m in data.get("models", [])]
    except (json.JSONDecodeError, KeyError):
        return []


def save_models(models: list[ModelConfig]) -> None:
    data = {"models": [asdict(m) for m in models]}
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def add_model(remark: str, model: str, api_url: str, api_key: str) -> ModelConfig:
    models = load_models()
    new_model = ModelConfig(remark=remark, model=model, api_url=api_url, api_key=api_key)
    models.append(new_model)
    save_models(models)
    return new_model


def delete_model(index: int) -> bool:
    models = load_models()
    if 0 <= index < len(models):
        models.pop(index)
        save_models(models)
        return True
    return False
```

- [ ] **Step 2: 验证 config 模块可导入**

```bash
python -c "from config import load_models, add_model; print('OK')"
```

Expected: 输出 `OK`，无报错。

---

### Task 3: 实现 converter.py - 请求转换

**Files:**
- Create: `converter.py`

- [ ] **Step 1: 写请求转换函数**

```python
"""Responses API ↔ Chat Completions API 格式转换"""


def request_to_chat(body: dict) -> dict:
    """将 Responses API 请求体转为 Chat Completions 请求体"""
    messages = []

    # instructions → system message
    instructions = body.get("instructions")
    if instructions:
        messages.append({"role": "system", "content": instructions})

    # input 数组 → messages
    input_items = body.get("input", [])
    for item in input_items:
        role = item.get("role", "user")
        content = item.get("content", "")
        # content 可能是字符串或数组
        if isinstance(content, list):
            # 提取 text 内容
            text_parts = []
            for part in content:
                if isinstance(part, dict):
                    if part.get("type") == "input_text":
                        text_parts.append(part.get("text", ""))
                    elif "text" in part:
                        text_parts.append(part["text"])
                elif isinstance(part, str):
                    text_parts.append(part)
            content = "".join(text_parts)
        messages.append({"role": role, "content": content})

    chat_body = {
        "model": body.get("model", ""),
        "messages": messages,
    }

    # 透传可选参数
    for resp_key, chat_key in [
        ("stream", "stream"),
        ("temperature", "temperature"),
        ("top_p", "top_p"),
    ]:
        if resp_key in body:
            chat_body[chat_key] = body[resp_key]

    if "max_output_tokens" in body:
        chat_body["max_tokens"] = body["max_output_tokens"]

    # tools 转换
    tools = body.get("tools")
    if tools:
        chat_body["tools"] = _convert_tools_to_chat(tools)

    return chat_body


def _convert_tools_to_chat(tools: list) -> list:
    """Responses API tools → Chat Completions tools"""
    result = []
    for tool in tools:
        chat_tool = {"type": tool.get("type", "function")}
        if "name" in tool:
            chat_tool["function"] = {
                "name": tool["name"],
                "description": tool.get("description", ""),
                "parameters": tool.get("parameters", {}),
            }
        result.append(chat_tool)
    return result
```

- [ ] **Step 2: 验证导入**

```bash
python -c "from converter import request_to_chat; print('OK')"
```

Expected: `OK`

---

### Task 4: 实现 converter.py - 响应转换（非流式）

**Files:**
- Modify: `converter.py` (追加)

- [ ] **Step 1: 追加响应转换函数**

在 `converter.py` 末尾追加:

```python
def response_from_chat(chat_response: dict) -> dict:
    """将 Chat Completions 响应转为 Responses API 响应"""
    choice = chat_response.get("choices", [{}])[0]
    message = choice.get("message", {})
    content = message.get("content", "")

    output = []
    if content:
        output.append({
            "type": "message",
            "id": "msg_" + chat_response.get("id", ""),
            "role": "assistant",
            "content": [{"type": "output_text", "text": content}],
        })

    status_map = {
        "stop": "completed",
        "length": "completed",
        "content_filter": "incomplete",
        "tool_calls": "incomplete",
    }
    finish_reason = choice.get("finish_reason", "stop")

    resp = {
        "id": chat_response.get("id", ""),
        "object": "response",
        "created_at": chat_response.get("created", 0),
        "model": chat_response.get("model", ""),
        "status": status_map.get(finish_reason, "completed"),
        "output": output,
    }

    usage = chat_response.get("usage")
    if usage:
        resp["usage"] = {
            "input_tokens": usage.get("prompt_tokens", 0),
            "output_tokens": usage.get("completion_tokens", 0),
            "total_tokens": usage.get("total_tokens", 0),
        }

    return resp
```

- [ ] **Step 2: 验证导入**

```bash
python -c "from converter import request_to_chat, response_from_chat; print('OK')"
```

Expected: `OK`

---

### Task 5: 实现 converter.py - 流式转换

**Files:**
- Modify: `converter.py` (追加)

- [ ] **Step 1: 追加流式转换生成器**

在 `converter.py` 末尾追加:

```python
import json


async def stream_convert(response_stream):
    """将 Chat Completions SSE 流转为 Responses API SSE 流"""
    async for line in response_stream.aiter_lines():
        if not line or not line.startswith("data: "):
            continue

        data_str = line[6:]
        if data_str == "[DONE]":
            yield "data: [DONE]\n\n"
            continue

        try:
            chat_chunk = json.loads(data_str)
            resp_chunk = _convert_stream_chunk(chat_chunk)
            yield f"data: {json.dumps(resp_chunk)}\n\n"
        except json.JSONDecodeError:
            continue


def _convert_stream_chunk(chat_chunk: dict) -> dict:
    """转换单个 SSE chunk"""
    choice = chat_chunk.get("choices", [{}])[0]
    delta = choice.get("delta", {})
    content = delta.get("content", "")

    resp_chunk = {
        "id": chat_chunk.get("id", ""),
        "object": "response.output_text.delta",
        "model": chat_chunk.get("model", ""),
    }

    if content:
        resp_chunk["delta"] = content

    finish_reason = choice.get("finish_reason")
    if finish_reason:
        resp_chunk["status"] = "completed" if finish_reason == "stop" else "incomplete"

    return resp_chunk
```

- [ ] **Step 2: 验证导入**

```bash
python -c "from converter import request_to_chat, response_from_chat, stream_convert; print('OK')"
```

Expected: `OK`

---

### Task 6: 实现 main.py - CLI 模型管理

**Files:**
- Create: `main.py`

- [ ] **Step 1: 写 CLI 和服务器主入口**

```python
"""API 中转站 - 主入口"""
import sys
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse, JSONResponse
import httpx
import json
from config import load_models, add_model, delete_model, ModelConfig, DEFAULT_PORT
from converter import request_to_chat, response_from_chat, stream_convert

# 全局当前模型配置
current_config: ModelConfig | None = None


def show_menu() -> ModelConfig | None:
    """显示模型列表，返回用户选择的模型"""
    models = load_models()

    print("\n===== API 中转站 =====")
    if models:
        print("\n已保存的模型:")
        for i, m in enumerate(models, 1):
            print(f"  {i}. {m.remark}")
    else:
        print("\n暂无已保存的模型")

    print("\n请输入序号选择模型，或输入 'a' 添加新模型: ", end="")
    choice = input().strip()

    if choice.lower() == "a":
        return add_model_flow()

    try:
        idx = int(choice) - 1
        if 0 <= idx < len(models):
            return models[idx]
        else:
            print("无效的序号")
            return show_menu()
    except ValueError:
        print("无效的输入")
        return show_menu()


def add_model_flow() -> ModelConfig:
    """交互式添加新模型"""
    print()
    remark = input("请输入显示名称（备注）: ").strip()
    if not remark:
        print("显示名称不能为空")
        return add_model_flow()

    api_url = input("请输入 API 地址: ").strip()
    if not api_url:
        print("API 地址不能为空")
        return add_model_flow()

    model = input("请输入模型名称（API 用）: ").strip()
    if not model:
        print("模型名称不能为空")
        return add_model_flow()

    api_key = input("请输入 API Key: ").strip()
    if not api_key:
        print("API Key 不能为空")
        return add_model_flow()

    new_model = add_model(remark=remark, model=model, api_url=api_url, api_key=api_key)
    print(f"\n✓ 模型 '{remark}' 已保存！")
    return new_model
```

- [ ] **Step 2: 验证 CLI 模块语法**

```bash
python -c "import main; print('OK')"
```

Expected: `OK`

---

### Task 7: 实现 main.py - FastAPI 路由和服务启动

**Files:**
- Modify: `main.py` (追加路由和启动逻辑)

- [ ] **Step 1: 追加 FastAPI 应用和路由**

在 `main.py` 末尾追加:

```python
app = FastAPI(title="API 中转站")


@app.post("/v1/responses")
async def proxy_responses(request: Request):
    """代理 Responses API 请求"""
    body = await request.json()
    chat_body = request_to_chat(body)

    is_stream = body.get("stream", False)

    if is_stream:
        return StreamingResponse(
            _streaming_proxy(chat_body),
            media_type="text/event-stream",
        )
    else:
        return await _non_streaming_proxy(chat_body)


async def _non_streaming_proxy(chat_body: dict):
    """非流式代理"""
    headers = {
        "Authorization": f"Bearer {current_config.api_key}",
        "Content-Type": "application/json",
    }
    async with httpx.AsyncClient(timeout=300.0) as client:
        try:
            resp = await client.post(
                current_config.api_url,
                json=chat_body,
                headers=headers,
            )
            resp.raise_for_status()
            chat_response = resp.json()
            return JSONResponse(content=response_from_chat(chat_response))
        except httpx.HTTPStatusError as e:
            return JSONResponse(
                status_code=e.response.status_code,
                content={"error": str(e), "detail": e.response.text[:500]},
            )
        except httpx.RequestError as e:
            return JSONResponse(
                status_code=502,
                content={"error": "后端不可达", "detail": str(e)},
            )


async def _streaming_proxy(chat_body: dict):
    """流式代理"""
    headers = {
        "Authorization": f"Bearer {current_config.api_key}",
        "Content-Type": "application/json",
    }
    async with httpx.AsyncClient(timeout=300.0) as client:
        try:
            async with client.stream(
                "POST",
                current_config.api_url,
                json=chat_body,
                headers=headers,
            ) as resp:
                resp.raise_for_status()
                async for chunk in stream_convert(resp):
                    yield chunk
        except httpx.HTTPStatusError:
            yield "data: [DONE]\n\n"
        except httpx.RequestError:
            yield "data: [DONE]\n\n"


def main():
    global current_config

    config = show_menu()
    if config is None:
        print("未选择模型，退出")
        sys.exit(0)

    current_config = config
    print(f"\n✓ 中转站已启动！")
    print(f"  Codex/ccswitch 请使用: http://127.0.0.1:{DEFAULT_PORT}/v1/responses")
    print(f"  当前模型: {config.remark}")
    print()

    uvicorn.run(app, host="127.0.0.1", port=DEFAULT_PORT, log_level="warning")


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: 启动测试**

```bash
python main.py
```

Expected: 显示模型列表，可选择或添加模型，选模型后服务器启动于 127.0.0.1:8899。

---

### Task 8: 端到端验证

- [ ] **Step 1: 添加一个测试模型并启动**

```bash
python main.py
# 输入 a 添加模型
# 显示名称: test
# API 地址: https://api.openai.com/v1/chat/completions (或任意可用的 Chat Completions 端点)
# 模型名称: gpt-4o-mini
# API Key: sk-xxx
# 选择 1 启动
```

Expected: 服务器启动，显示 `http://127.0.0.1:8899/v1/responses`。

- [ ] **Step 2: 发送测试请求**

```bash
curl -X POST http://127.0.0.1:8899/v1/responses \
  -H "Content-Type: application/json" \
  -d '{"model":"gpt-4o-mini","instructions":"You are helpful.","input":[{"role":"user","content":"Say hello in Chinese"}]}'
```

Expected: 返回 Responses API 格式的 JSON 响应，包含 `output` 数组。

- [ ] **Step 3: 测试流式请求**

```bash
curl -X POST http://127.0.0.1:8899/v1/responses \
  -H "Content-Type: application/json" \
  -d '{"model":"gpt-4o-mini","input":[{"role":"user","content":"Hi"}],"stream":true}'
```

Expected: SSE 流式响应，数据块持续到达。
