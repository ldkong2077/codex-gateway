"""codex-gateway - 主入口"""
import hmac
import os
import uuid
import webbrowser
from datetime import datetime

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse, JSONResponse, FileResponse
import httpx

from .config import (
    load_models, add_model, update_model, delete_model,
    get_stats, update_stats, reset_stats, add_log, get_logs,
    save_active_index, stats as global_stats,
    PROVIDER_PRESETS, DEFAULT_PORT,
    resolve_api_key, mask_api_key,
)

app = FastAPI(title="codex-gateway")


def _auth_token() -> str:
    return os.environ.get("GATEWAY_AUTH_TOKEN", "").strip()


def _allow_insecure_public_bind() -> bool:
    return os.environ.get("GATEWAY_ALLOW_INSECURE", "").lower() in ("1", "true", "yes")


def _is_public_host(host: str) -> bool:
    return host in ("0.0.0.0", "::") or host.startswith("0.")


def validate_startup_security(host: str) -> None:
    if _is_public_host(host) and not _auth_token() and not _allow_insecure_public_bind():
        raise RuntimeError(
            "Refusing to bind to a public interface without GATEWAY_AUTH_TOKEN. "
            "Set GATEWAY_AUTH_TOKEN, bind to 127.0.0.1, or explicitly set "
            "GATEWAY_ALLOW_INSECURE=true for a trusted private environment."
        )


@app.middleware("http")
async def require_gateway_auth(request: Request, call_next):
    token = _auth_token()
    if not token or not request.url.path.startswith(("/api/", "/v1/")):
        return await call_next(request)

    auth = request.headers.get("authorization", "")
    candidate = ""
    if auth.lower().startswith("bearer "):
        candidate = auth[7:].strip()
    else:
        candidate = request.headers.get("x-codex-gateway-token", "").strip()

    if not hmac.compare_digest(candidate, token):
        return JSONResponse(status_code=401, content={"error": "Unauthorized"})

    return await call_next(request)


# ========== 静态文件 ==========

@app.get("/")
async def index():
    return FileResponse(os.path.join(os.path.dirname(os.path.dirname(__file__)), "web", "static", "index.html"))


# ========== API 端点 ==========

@app.get("/api/models")
async def list_models():
    models = load_models()
    return {
        "models": [
            {
                "remark": m.remark,
                "model": m.model,
                "api_url": m.api_url,
                "api_key": mask_api_key(m.api_key),
                "provider": m.provider,
                "system_prompt": m.system_prompt,
                "show_reasoning": m.show_reasoning,
            }
            for m in models
        ],
        "active_index": global_stats.get("active_index", -1),
        "providers": PROVIDER_PRESETS,
    }


@app.post("/api/models")
async def api_add_model(body: dict):
    try:
        m = add_model(
            remark=body.get("remark", ""),
            model=body.get("model", ""),
            api_url=body.get("api_url", ""),
            api_key=body.get("api_key", ""),
            provider=body.get("provider", "deepseek"),
            system_prompt=body.get("system_prompt", ""),
            show_reasoning=body.get("show_reasoning", False),
        )
        return {"ok": True, "model": m.remark}
    except ValueError as e:
        return JSONResponse(status_code=400, content={"error": str(e)})


@app.put("/api/models/{index}")
async def api_update_model(index: int, body: dict):
    try:
        m = update_model(
            index,
            remark=body.get("remark", ""),
            model=body.get("model", ""),
            api_url=body.get("api_url", ""),
            api_key=body.get("api_key", ""),
            provider=body.get("provider", "deepseek"),
            system_prompt=body.get("system_prompt", ""),
            show_reasoning=body.get("show_reasoning", False),
        )
    except ValueError as e:
        return JSONResponse(status_code=400, content={"error": str(e)})
    if m:
        return {"ok": True}
    return JSONResponse(status_code=404, content={"error": "模型不存在"})


@app.delete("/api/models/{index}")
async def api_delete_model(index: int):
    ok = delete_model(index)
    if ok:
        return {"ok": True}
    return JSONResponse(status_code=404, content={"error": "模型不存在"})


@app.post("/api/switch/{index}")
async def switch_to_model(index: int):
    models = load_models()
    if 0 <= index < len(models):
        save_active_index(index)
        config = models[index]
        add_log(_now(), config.model, f"切换到模型: {config.remark}")
        return {"ok": True, "remark": config.remark, "model": config.model}
    return JSONResponse(status_code=404, content={"error": "模型不存在"})


@app.get("/api/stats")
async def get_statistics():
    s = get_stats()
    models = load_models()
    active = None
    if 0 <= s.get("active_index", -1) < len(models):
        active = models[s["active_index"]].remark
    return {
        "total_requests": s.get("total_requests", 0),
        "total_input_tokens": s.get("total_input_tokens", 0),
        "total_output_tokens": s.get("total_output_tokens", 0),
        "active_model": active,
    }


@app.post("/api/stats/reset")
async def reset_statistics():
    from .config import reset_stats, get_stats
    reset_stats()
    return {"ok": True, "stats": get_stats()}


@app.get("/api/logs")
async def get_logs_api():
    return {"logs": get_logs()}


@app.get("/api/export")
async def export_config():
    """导出配置（不含 API Key）"""
    from .config import export_models
    return export_models()


@app.post("/api/import")
async def import_config(request: Request):
    """导入配置"""
    from .config import import_models
    body = await request.json()
    data = body.get("data", {})
    api_keys = body.get("api_keys", {})
    count = import_models(data, api_keys)
    return {"ok": True, "imported": count}


# ========== 代理核心 ==========

@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/v1/responses")
async def proxy_responses(request: Request):
    from .converter import request_to_chat, response_from_chat

    body = await request.json()
    ts = _now()

    models = load_models()
    idx = global_stats.get("active_index", -1)
    if not (0 <= idx < len(models)):
        add_log(ts, "", "错误: 未选择模型，请先在Web界面选择模型", error=True)
        return JSONResponse(status_code=400, content={"error": "未选择模型，请在Web界面选择模型"})

    config = models[idx]
    model_name = config.model

    try:
        body["_api_url"] = config.api_url
        body["_provider"] = config.provider
        chat_body = request_to_chat(body)
        chat_body["model"] = model_name

        # 自定义系统提示词
        if config.system_prompt:
            for msg in chat_body.get("messages", []):
                if msg["role"] == "system":
                    msg["content"] = config.system_prompt
                    break
            else:
                chat_body.setdefault("messages", []).insert(0, {"role": "system", "content": config.system_prompt})

        add_log(ts, model_name, f"请求: stream={body.get('stream', False)}, model={body.get('model', '?')}")

        if body.get("stream", False):
            return StreamingResponse(
                _streaming_proxy(chat_body, body, ts, model_name, config.show_reasoning),
                media_type="text/event-stream",
                headers={
                    "Cache-Control": "no-cache",
                    "Connection": "keep-alive",
                    "X-Accel-Buffering": "no",
                },
            )
        else:
            return await _non_streaming_proxy(chat_body, ts, model_name, config.show_reasoning)
    except Exception as e:
        add_log(ts, model_name, f"异常: {str(e)}", error=True)
        return JSONResponse(status_code=500, content={"error": str(e)})


def _http_client() -> httpx.AsyncClient:
    verify_tls = os.environ.get("GATEWAY_VERIFY_TLS", "true").lower() not in ("0", "false", "no")
    return httpx.AsyncClient(timeout=httpx.Timeout(300.0, connect=30.0), verify=verify_tls, http2=False)


async def _non_streaming_proxy(chat_body: dict, ts: str, model_name: str, show_reasoning: bool):
    from .converter import response_from_chat

    models = load_models()
    idx = global_stats.get("active_index", -1)
    if not (0 <= idx < len(models)):
        return JSONResponse(status_code=400, content={"error": "未选择模型"})

    config = models[idx]
    headers = {
        "Authorization": f"Bearer {resolve_api_key(config.api_key)}",
        "Content-Type": "application/json",
    }
    async with _http_client() as client:
        try:
            resp = await client.post(config.api_url, json=chat_body, headers=headers)
            resp.raise_for_status()
            chat_response = resp.json()

            usage = chat_response.get("usage", {})
            input_toks = usage.get("prompt_tokens", 0)
            output_toks = usage.get("completion_tokens", 0)
            update_stats(input_toks, output_toks)
            add_log(ts, model_name, f"响应成功: {chat_response.get('choices', [{}])[0].get('message', {}).get('content', '')[:100]}...")

            return JSONResponse(content=response_from_chat(chat_response, show_reasoning))
        except httpx.HTTPStatusError as e:
            msg = f"后端错误 {e.response.status_code}: {e.response.text[:200]}"
            add_log(ts, model_name, msg, error=True)
            return JSONResponse(status_code=e.response.status_code, content={"error": msg})
        except Exception as e:
            msg = f"后端不可达: {str(e)}"
            add_log(ts, model_name, msg, error=True)
            return JSONResponse(status_code=502, content={"error": msg})


async def _streaming_proxy(chat_body: dict, body: dict, ts: str, model_name: str, show_reasoning: bool):
    from .converter import stream_convert, _sse

    models = load_models()
    idx = global_stats.get("active_index", -1)
    if not (0 <= idx < len(models)):
        yield _sse("response.completed", {
            "type": "response.completed",
            "response": {"id": "err", "object": "response", "model": model_name, "status": "failed", "output": []},
        })
        yield "data: [DONE]\n\n"
        return

    config = models[idx]
    headers = {
        "Authorization": f"Bearer {resolve_api_key(config.api_key)}",
        "Content-Type": "application/json",
    }
    rid = "resp_" + uuid.uuid4().hex[:24]
    mid = "msg_" + uuid.uuid4().hex[:24]
    chunk_count = 0

    try:
        async with _http_client() as client:
            async with client.stream("POST", config.api_url, json=chat_body, headers=headers) as resp:
                if resp.status_code >= 400:
                    body_text = await resp.aread()
                    add_log(ts, model_name, f"流式错误 {resp.status_code}: {body_text[:200]}", error=True)
                    raise httpx.HTTPStatusError(f"{resp.status_code}", request=resp.request, response=resp)

                async for chunk in stream_convert(resp, rid, mid, model_name, show_reasoning):
                    chunk_count += 1
                    yield chunk

                # 统计（取估算值）
                update_stats(int(chunk_count * 20), int(chunk_count * 30))
                add_log(ts, model_name, f"流式完成: {chunk_count} chunks")
    except httpx.HTTPStatusError as e:
        add_log(ts, model_name, f"流式HTTP错误 {e.response.status_code}", error=True)
        yield _sse("response.completed", {
            "type": "response.completed",
            "response": {"id": rid, "object": "response", "model": model_name, "status": "failed", "output": []},
        })
        yield "data: [DONE]\n\n"
    except Exception as e:
        add_log(ts, model_name, f"流式异常: {str(e)}", error=True)
        yield _sse("response.completed", {
            "type": "response.completed",
            "response": {"id": rid, "object": "response", "model": model_name, "status": "failed", "output": []},
        })
        yield "data: [DONE]\n\n"


def _now() -> str:
    return datetime.now().strftime("%H:%M:%S")


def main():
    port = int(os.environ.get("GATEWAY_PORT", str(DEFAULT_PORT)))

    models = load_models()
    idx = global_stats.get("active_index", -1)

    # 如果已有模型，启动时自动加载上次选中的
    if models and 0 <= idx < len(models):
        print(f"\n✓ 检测到上次选择的模型: {models[idx].remark}")
    elif models:
        # 没选中过但有模型，默认选第一个
        idx = 0
        save_active_index(idx)
        print(f"\n✓ 自动选中第一个模型: {models[idx].remark}")
    else:
        print(f"\n⚠ 暂无模型，请打开 Web 界面添加")
        print(f"  http://127.0.0.1:{port}")

    host = os.environ.get("GATEWAY_HOST", "127.0.0.1")
    validate_startup_security(host)
    display_host = "127.0.0.1" if host == "0.0.0.0" else host
    web_url = f"http://{display_host}:{port}/"
    print(f"\n{'='*40}")
    print(f"  codex-gateway 已启动")
    print(f"  Web 管理界面: {web_url}")
    print(f"  Codex 配置: http://{display_host}:{port}/v1")
    print(f"{'='*40}")
    print()

    # 自动打开浏览器
    try:
        webbrowser.open(web_url)
    except Exception:
        pass

    uvicorn.run(app, host=host, port=port, log_level="warning")


if __name__ == "__main__":
    main()
