# codex-gateway

轻量级 Codex 模型网关，将 Responses API 转换为 Chat Completions，支持 DeepSeek、GLM、Ollama 等第三方模型。

## 功能特性

- **格式转换**：将 Codex 的 Responses API 转换为各厂商的 Chat Completions API
- **多厂商支持**：DeepSeek、GLM、MiniMax、Ollama、LM Studio、Jan 及通用 OpenAI 兼容接口
- **Web UI**：可视化模型管理，一键切换
- **轻量级**：仅依赖 FastAPI 和 httpx

## 架构

```
Codex (Responses API) → codex-gateway → DeepSeek/GLM/Ollama (Chat Completions API)
```

## 快速开始

```bash
# 安装依赖
pip install -r requirements.txt

# 启动
python main.py

# 打开浏览器
open http://127.0.0.1:8899
```

## 配置

### 1. 添加模型

1. 打开 Web UI http://127.0.0.1:8899
2. 点击 "+ 添加模型"
3. 选择厂商（DeepSeek、GLM、Ollama 等）
4. 填写 API Key 和模型名称
5. 点击保存

### 2. 配置 Codex

在 Claude Desktop 配置中添加：

```json
{
  "model_provider": "custom",
  "model": "deepseek-v4-flash",
  "model_reasoning_effort": "high",
  "model_providers": {
    "custom": {
      "name": "custom",
      "wire_api": "responses",
      "requires_openai_auth": true,
      "base_url": "http://127.0.0.1:8899/v1"
    }
  }
}
```

## 支持的厂商

| 厂商 | API 地址 | 说明 |
|------|----------|------|
| DeepSeek | https://api.deepseek.com | 支持思考模式 |
| GLM | https://open.bigmodel.cn | 通用转发 |
| MiniMax | https://api.minimaxi.com | 特殊温度处理 |
| Ollama | http://localhost:11434 | 本地模型 |
| LM Studio | http://localhost:1234 | 本地模型 |
| Jan | http://localhost:1337 | 本地模型 |
| OpenAI | https://api.openai.com | 通用转发 |

## License

MIT