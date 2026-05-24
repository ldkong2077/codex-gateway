# codex-gateway

轻量级 Codex 模型网关，将 Responses API 转换为 Chat Completions，支持 DeepSeek、GLM、Ollama 等第三方模型。

## 功能特性

- **格式转换**：将 Codex 的 Responses API 转换为各厂商的 Chat Completions API
- **多厂商支持**：DeepSeek、GLM、MiniMax、Ollama、LM Studio、Jan 及通用 OpenAI 兼容接口
- **适配器架构**：各厂商特有参数差异由适配器处理（thinking 模式、temperature、reasoning 等）
- **Web UI**：可视化模型管理，一键切换，中英双语
- **安全性**：API Key 支持引用环境变量（`$MY_KEY` 或 `env:MY_KEY`），避免明文存储
- **配置导入导出**：分享配置时自动隐藏 API Key
- **轻量级**：运行时仅依赖 FastAPI、Uvicorn 和 httpx

## 架构

```
Codex (Responses API) → codex-gateway → DeepSeek/GLM/Ollama (Chat Completions API)
```

## 快速开始

```bash
# 建议在虚拟环境中安装依赖
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 启动（默认端口 8899）
python main.py

# 自定义端口
GATEWAY_PORT=8080 python main.py
```

浏览器自动打开 http://127.0.0.1:8899

## Docker

```bash
docker build -t codex-gateway .
docker run -p 8899:8899 \
  -e GATEWAY_PORT=8899 \
  -e GATEWAY_HOST=0.0.0.0 \
  -e GATEWAY_AUTH_TOKEN=change-me-long-random-token \
  -e CODEX_GATEWAY_CONFIG_DIR=/data \
  -v codex-gateway-data:/data \
  codex-gateway
```

## 配置

### 环境变量

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `GATEWAY_PORT` | `8899` | Web UI 和 API 监听端口 |
| `GATEWAY_HOST` | `127.0.0.1` | 监听地址，Docker 中使用 `0.0.0.0` |
| `GATEWAY_AUTH_TOKEN` | 未设置 | 可选 Bearer 鉴权令牌，用于 `/api/*` 和 `/v1/*`。绑定公网地址时必须设置 |
| `GATEWAY_ALLOW_INSECURE` | 未设置 | 仅限可信私有环境：设为 `true` 后允许 `0.0.0.0` 无令牌启动 |
| `CODEX_GATEWAY_CONFIG_DIR` | `~/.config/codex-gateway` | `models.json` 配置目录 |
| `CODEX_GATEWAY_CONFIG_FILE` | `<config_dir>/models.json` | 显式指定配置文件路径 |
| `GATEWAY_VERIFY_TLS` | `true` | 是否校验后端 HTTPS 证书 |

### 1. 添加模型

1. 打开 Web UI http://127.0.0.1:8899
2. 点击 "+ 添加模型"
3. 选择厂商（DeepSeek、GLM、Ollama 等）
4. 填写 API Key（支持 `$MY_API_KEY` 或 `env:MY_API_KEY` 引用环境变量）
5. 点击保存

### 2. 配置 Codex

在 Codex 配置中添加：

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
      "api_key": "change-me-long-random-token",
      "base_url": "http://127.0.0.1:8899/v1"
    }
  }
}
```

如果本地使用且未设置 `GATEWAY_AUTH_TOKEN`，可以省略 `api_key` 这一行。
当 Web UI 收到 401 响应时，会提示输入同一个网关令牌，并保存到浏览器 localStorage 供后续请求使用。

## 运行测试

```bash
pip install -e ".[dev]"
pytest
```

测试会使用隔离的临时配置目录，不需要真实厂商 API Key。

## 安全说明

- 推荐在 Web UI 中填写环境变量引用（如 `$DEEPSEEK_API_KEY` 或 `env:DEEPSEEK_API_KEY`），避免明文保存 API Key。
- 导出的配置不会包含 API Key。
- 不要在未设置 `GATEWAY_AUTH_TOKEN` 时将服务暴露到公网；绑定公网地址且无令牌时程序会拒绝启动，除非显式设置 `GATEWAY_ALLOW_INSECURE=true`。
- 默认开启 HTTPS 证书校验；仅在可信的自签名本地后端调试时设置 `GATEWAY_VERIFY_TLS=false`。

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
