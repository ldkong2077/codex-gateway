"""API tests - API 端点测试"""
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from main import app


@pytest_asyncio.fixture
async def client():
    # 每次测试前清空 models.json 确保独立测试环境
    import config as _config
    import os
    if os.path.exists(_config.CONFIG_FILE):
        os.remove(_config.CONFIG_FILE)
    _config.stats["active_index"] = -1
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
    assert data.get("ok") == True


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
    assert data.get("ok") == True
    assert data.get("remark") == "Model 0"

    # 切换到第二个模型
    res = await client.post("/api/switch/1")
    assert res.status_code == 200
    data = res.json()
    assert data.get("ok") == True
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
    assert res.json().get("ok") == True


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
    assert res.json().get("ok") == True


@pytest.mark.asyncio
async def test_delete_model_out_of_range(client):
    """删除不存在的模型应返回404"""
    res = await client.delete("/api/models/999")
    assert res.status_code == 404
    assert "error" in res.json()


@pytest.mark.asyncio
async def test_proxy_no_model_selected(client):
    """未选模型时应返回错误"""
    import config
    # 强制重置全局状态，确保无模型选中
    config.stats["active_index"] = -1
    res = await client.post("/v1/responses", json={
        "model": "test",
        "input": [{"role": "user", "content": "hi"}]
    })
    assert res.status_code == 400
    assert "未选择模型" in res.text or "error" in res.text.lower()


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
    assert last_model["show_reasoning"] == True