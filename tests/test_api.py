"""API tests - API 端点测试"""
import os
import sys

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import httpx

from codex_gateway import main as main_module
from codex_gateway.main import app


@pytest_asyncio.fixture
async def client(tmp_path, monkeypatch):
    # 每次测试前清空 models.json 确保独立测试环境
    from codex_gateway import config as _config
    config_dir = tmp_path / "config"
    monkeypatch.setattr(_config, "CONFIG_DIR", str(config_dir))
    monkeypatch.setattr(_config, "CONFIG_FILE", str(config_dir / "models.json"))
    monkeypatch.delenv("GATEWAY_AUTH_TOKEN", raising=False)
    monkeypatch.delenv("GATEWAY_ALLOW_INSECURE", raising=False)
    _config.stats["active_index"] = -1
    _config.reset_stats()
    _config.logs.clear()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


@pytest.mark.asyncio
async def test_health(client):
    """健康检查端点"""
    res = await client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


@pytest.mark.asyncio
async def test_list_models_empty(client):
    """空模型列表"""
    res = await client.get("/api/models")
    assert res.status_code == 200
    data = res.json()
    assert "models" in data
    assert "active_index" in data
    assert "providers" in data


@pytest.mark.asyncio
async def test_auth_token_required_for_protected_routes(client, monkeypatch):
    """设置 GATEWAY_AUTH_TOKEN 后，受保护端点必须带 Bearer token"""
    monkeypatch.setenv("GATEWAY_AUTH_TOKEN", "secret-token")

    res = await client.get("/health")
    assert res.status_code == 200

    res = await client.get("/api/models")
    assert res.status_code == 401

    res = await client.get("/api/models", headers={"Authorization": "Bearer secret-token"})
    assert res.status_code == 200


def test_public_bind_requires_auth_token(monkeypatch):
    """公网监听必须配置鉴权令牌，除非显式允许不安全模式"""
    monkeypatch.delenv("GATEWAY_AUTH_TOKEN", raising=False)
    monkeypatch.delenv("GATEWAY_ALLOW_INSECURE", raising=False)

    with pytest.raises(RuntimeError):
        main_module.validate_startup_security("0.0.0.0")

    monkeypatch.setenv("GATEWAY_AUTH_TOKEN", "secret-token")
    main_module.validate_startup_security("0.0.0.0")


@pytest.mark.asyncio
async def test_add_model(client):
    """添加模型"""
    payload = {
        "remark": "Test DeepSeek",
        "model": "deepseek-v4-flash",
        "api_url": "https://api.deepseek.com",
        "api_key": "test-key-123",
        "provider": "deepseek",
        "system_prompt": "",
        "show_reasoning": False,
    }
    res = await client.post("/api/models", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data.get("ok")


@pytest.mark.asyncio
async def test_add_model_invalid_provider(client):
    """无效 provider 应返回错误"""
    payload = {
        "remark": "Invalid",
        "model": "deepseek-v4-flash",
        "api_url": "https://api.deepseek.com",
        "api_key": "test-key",
        "provider": "invalid_provider",
        "system_prompt": "",
        "show_reasoning": False,
    }
    res = await client.post("/api/models", json=payload)
    assert res.status_code == 400
    assert "error" in res.json() or "不支持" in res.text


@pytest.mark.asyncio
async def test_add_model_invalid_model(client):
    """无效模型名应返回错误"""
    payload = {
        "remark": "Bad Model",
        "model": "not-a-real-model",
        "api_url": "https://api.deepseek.com",
        "api_key": "test-key",
        "provider": "deepseek",
        "system_prompt": "",
        "show_reasoning": False,
    }
    res = await client.post("/api/models", json=payload)
    assert res.status_code == 400
    assert "error" in res.json() or "不支持" in res.text


@pytest.mark.asyncio
async def test_switch_model(client):
    """切换模型"""
    # 先添加两个模型
    for i in range(2):
        payload = {
            "remark": f"Model {i}",
            "model": "deepseek-v4-flash",
            "api_url": "https://api.deepseek.com",
            "api_key": f"key-{i}",
            "provider": "deepseek",
            "system_prompt": "",
            "show_reasoning": False,
        }
        await client.post("/api/models", json=payload)

    # 切换到第一个模型
    res = await client.post("/api/switch/0")
    assert res.status_code == 200
    data = res.json()
    assert data.get("ok")
    assert data.get("remark") == "Model 0"

    # 切换到第二个模型
    res = await client.post("/api/switch/1")
    assert res.status_code == 200
    data = res.json()
    assert data.get("ok")
    assert data.get("remark") == "Model 1"


@pytest.mark.asyncio
async def test_switch_model_out_of_range(client):
    """切换不存在的模型应返回404"""
    res = await client.post("/api/switch/999")
    assert res.status_code == 404
    assert "error" in res.json()


@pytest.mark.asyncio
async def test_update_model(client):
    """更新模型"""
    # 先添加模型
    payload = {
        "remark": "Original",
        "model": "deepseek-v4-flash",
        "api_url": "https://api.deepseek.com",
        "api_key": "key-original",
        "provider": "deepseek",
        "system_prompt": "",
        "show_reasoning": False,
    }
    res = await client.post("/api/models", json=payload)
    assert res.status_code == 200

    # 更新模型
    update_payload = {
        "remark": "Updated",
        "model": "deepseek-v4-pro",
        "api_url": "https://api.deepseek.com",
        "api_key": "key-updated",
        "provider": "deepseek",
        "system_prompt": "You are helpful.",
        "show_reasoning": True,
    }
    res = await client.put("/api/models/0", json=update_payload)
    assert res.status_code == 200
    assert res.json().get("ok")


@pytest.mark.asyncio
async def test_update_model_preserves_api_key_when_empty(client):
    """编辑模型但不填写 API Key 时应保留原密钥"""
    from codex_gateway import config

    await client.post("/api/models", json={
        "remark": "Original",
        "model": "deepseek-v4-flash",
        "api_url": "https://api.deepseek.com",
        "api_key": "key-original-secret",
        "provider": "deepseek",
        "system_prompt": "",
        "show_reasoning": False,
    })

    res = await client.get("/api/models")
    listed = res.json()["models"][0]
    assert listed["api_key_set"] is True
    assert listed["api_key_display"] == "key-***cret"

    res = await client.put("/api/models/0", json={
        "remark": "Updated",
        "model": "deepseek-v4-pro",
        "api_url": "https://api.deepseek.com",
        "api_key": "",
        "provider": "deepseek",
        "system_prompt": "Updated prompt",
        "show_reasoning": True,
    })

    assert res.status_code == 200
    model = config.load_models()[0]
    assert model.api_key == "key-original-secret"
    assert model.remark == "Updated"


@pytest.mark.asyncio
async def test_update_model_ignores_masked_api_key(client):
    """前端误提交脱敏 Key 时也不能覆盖真实密钥"""
    from codex_gateway import config

    await client.post("/api/models", json={
        "remark": "Original",
        "model": "deepseek-v4-flash",
        "api_url": "https://api.deepseek.com",
        "api_key": "abcd1234secret",
        "provider": "deepseek",
        "system_prompt": "",
        "show_reasoning": False,
    })

    res = await client.put("/api/models/0", json={
        "remark": "Updated",
        "model": "deepseek-v4-flash",
        "api_url": "https://api.deepseek.com",
        "api_key": "abcd***cret",
        "provider": "deepseek",
        "system_prompt": "",
        "show_reasoning": False,
    })

    assert res.status_code == 200
    assert config.load_models()[0].api_key == "abcd1234secret"


@pytest.mark.asyncio
async def test_update_model_out_of_range(client):
    """更新不存在的模型应返回404"""
    update_payload = {
        "remark": "X",
        "model": "deepseek-v4-flash",
        "api_url": "https://api.deepseek.com",
        "api_key": "key",
        "provider": "deepseek",
        "system_prompt": "",
        "show_reasoning": False,
    }
    res = await client.put("/api/models/999", json=update_payload)
    assert res.status_code == 404
    assert "error" in res.json()


@pytest.mark.asyncio
async def test_delete_model(client):
    """删除模型"""
    # 先添加模型
    payload = {
        "remark": "ToDelete",
        "model": "deepseek-v4-flash",
        "api_url": "https://api.deepseek.com",
        "api_key": "key-delete",
        "provider": "deepseek",
        "system_prompt": "",
        "show_reasoning": False,
    }
    res = await client.post("/api/models", json=payload)
    assert res.status_code == 200

    # 删除模型
    res = await client.delete("/api/models/0")
    assert res.status_code == 200
    assert res.json().get("ok")


@pytest.mark.asyncio
async def test_delete_model_out_of_range(client):
    """删除不存在的模型应返回404"""
    res = await client.delete("/api/models/999")
    assert res.status_code == 404
    assert "error" in res.json()


@pytest.mark.asyncio
async def test_proxy_no_model_selected(client):
    """未选模型时应返回错误"""
    from codex_gateway import config
    # 强制重置全局状态，确保无模型选中
    config.stats["active_index"] = -1
    res = await client.post("/v1/responses", json={
        "model": "test",
        "input": [{"role": "user", "content": "hi"}]
    })
    assert res.status_code == 400
    assert "未选择模型" in res.text or "error" in res.text.lower()


@pytest.mark.asyncio
async def test_proxy_non_streaming_forwards_and_converts(client, monkeypatch):
    """非流式代理应转发 Chat Completions 请求并返回 Responses 格式"""
    monkeypatch.setenv("TEST_GATEWAY_API_KEY", "resolved-key")
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["headers"] = dict(request.headers)
        captured["json"] = json_loads(request.content)
        return httpx.Response(
            200,
            json={
                "id": "chatcmpl_test",
                "created": 123,
                "model": "deepseek-v4-flash",
                "choices": [{"message": {"content": "Hello from backend"}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 3, "completion_tokens": 4, "total_tokens": 7},
            },
        )

    monkeypatch.setattr(
        main_module,
        "_http_client",
        lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )

    await client.post("/api/models", json={
        "remark": "Proxy Model",
        "model": "deepseek-v4-flash",
        "api_url": "https://api.deepseek.com",
        "api_key": "$TEST_GATEWAY_API_KEY",
        "provider": "deepseek",
        "system_prompt": "Configured system prompt",
        "show_reasoning": False,
    })

    res = await client.post("/v1/responses", json={
        "model": "ignored-by-gateway",
        "input": [{"role": "user", "content": "hi"}],
        "max_output_tokens": 16,
    })

    assert res.status_code == 200
    data = res.json()
    assert data["object"] == "response"
    assert data["output"][0]["content"][0]["text"] == "Hello from backend"
    assert captured["url"] == "https://api.deepseek.com/v1/chat/completions"
    assert captured["headers"]["authorization"] == "Bearer resolved-key"
    assert captured["json"]["model"] == "deepseek-v4-flash"
    assert captured["json"]["max_tokens"] == 16
    assert captured["json"]["messages"][0] == {"role": "system", "content": "Configured system prompt"}
    assert captured["json"]["messages"][1] == {"role": "user", "content": "hi"}


@pytest.mark.asyncio
async def test_get_stats(client):
    """获取统计信息"""
    res = await client.get("/api/stats")
    assert res.status_code == 200
    data = res.json()
    assert "total_requests" in data
    assert "total_input_tokens" in data
    assert "total_output_tokens" in data
    assert "active_model" in data


def json_loads(raw: bytes):
    import json
    return json.loads(raw.decode("utf-8"))


@pytest.mark.asyncio
async def test_get_logs(client):
    """获取日志"""
    res = await client.get("/api/logs")
    assert res.status_code == 200
    data = res.json()
    assert "logs" in data
    assert isinstance(data["logs"], list)


@pytest.mark.asyncio
async def test_list_models_after_add(client):
    """添加模型后列表应包含该模型"""
    # 先添加一个模型
    payload = {
        "remark": "ListedModel",
        "model": "deepseek-v4-flash",
        "api_url": "https://api.deepseek.com",
        "api_key": "test-key-list",
        "provider": "deepseek",
        "system_prompt": "You are a test.",
        "show_reasoning": True,
    }
    await client.post("/api/models", json=payload)

    # 列出模型
    res = await client.get("/api/models")
    assert res.status_code == 200
    data = res.json()
    assert len(data["models"]) >= 1
    # 检查最后一个添加的模型
    last_model = data["models"][-1]
    assert last_model["remark"] == "ListedModel"
    assert last_model["model"] == "deepseek-v4-flash"
    assert last_model["provider"] == "deepseek"
    assert last_model["show_reasoning"]


def test_corrupt_config_backed_up(tmp_path, monkeypatch):
    """配置文件损坏时应备份为 .corrupt.*.bak 而不是静默覆盖"""
    from codex_gateway import config as config_module
    cfg = tmp_path / "models.json"
    cfg.write_text("{ this is not valid json", encoding="utf-8")
    monkeypatch.setattr(config_module, "CONFIG_DIR", str(tmp_path))
    monkeypatch.setattr(config_module, "CONFIG_FILE", str(cfg))

    result = config_module.load_models()
    assert result == []
    assert not cfg.exists(), "损坏文件应被移走"
    backups = list(tmp_path.glob("models.json.corrupt.*.bak"))
    assert len(backups) == 1, "应生成一个备份文件"
    assert "not valid json" in backups[0].read_text(encoding="utf-8")
