# codex-gateway

A lightweight Codex model gateway that converts Responses API to Chat Completions, enabling Codex to use third-party models like DeepSeek, GLM, and local models like Ollama.

## Features

- **API Format Conversion**: Converts Codex's Responses API to any Chat Completions compatible backend
- **Multiple Providers**: Support for DeepSeek, GLM, MiniMax, Ollama, LM Studio, Jan, and any OpenAI-compatible API
- **Adapter Architecture**: Vendor-specific adapters handle API differences (thinking mode, temperature, reasoning, etc.)
- **Web UI**: Visual model management with one-click switching, i18n (Chinese/English)
- **Security**: API keys can reference environment variables (`$MY_KEY` or `env:MY_KEY`) instead of plaintext
- **Config Import/Export**: Share configurations without exposing API keys
- **Lightweight**: Minimal runtime dependencies: FastAPI, Uvicorn, and httpx

## Architecture

```
Codex (Responses API) → codex-gateway → DeepSeek/GLM/Ollama (Chat Completions API)
```

## Quick Start

```bash
# Install dependencies in a virtual environment
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Start (default port 8899)
python main.py

# Or specify a custom port
GATEWAY_PORT=8080 python main.py
```

Open browser at http://127.0.0.1:8899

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

## Configuration

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `GATEWAY_PORT` | `8899` | Web UI and API listen port |
| `GATEWAY_HOST` | `127.0.0.1` | Listen host. Use `0.0.0.0` in Docker |
| `GATEWAY_AUTH_TOKEN` | unset | Optional bearer token for `/api/*` and `/v1/*`. Required when binding a public interface |
| `GATEWAY_ALLOW_INSECURE` | unset | Set to `true` only to allow `0.0.0.0` without `GATEWAY_AUTH_TOKEN` in trusted private environments |
| `CODEX_GATEWAY_CONFIG_DIR` | `~/.config/codex-gateway` | Directory for `models.json` |
| `CODEX_GATEWAY_CONFIG_FILE` | `<config_dir>/models.json` | Explicit config file path |
| `GATEWAY_VERIFY_TLS` | `true` | Verify backend HTTPS certificates |

### 1. Add a Model

1. Open Web UI at http://127.0.0.1:8899
2. Click "+ Add Model"
3. Select provider (DeepSeek, GLM, Ollama, etc.)
4. Fill in API Key (supports `$MY_API_KEY` or `env:MY_API_KEY` for env var references)
5. Click Save

### 2. Configure Codex

Add to your Codex config:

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

If `GATEWAY_AUTH_TOKEN` is unset for local-only use, omit the `api_key` line.
When the Web UI receives a 401 response, it prompts for the same gateway token and stores it in browser local storage for later requests.

## Running Tests

```bash
pip install -e ".[dev]"
pytest
```

The test suite uses an isolated temporary config path and does not require real provider API keys.

## Security Notes

- Prefer environment-variable API keys (`$DEEPSEEK_API_KEY` or `env:DEEPSEEK_API_KEY`) instead of plaintext keys.
- Exported configs intentionally omit API keys.
- Do not expose the service publicly without `GATEWAY_AUTH_TOKEN`; startup refuses public binds without a token unless `GATEWAY_ALLOW_INSECURE=true` is set.
- HTTPS certificate verification is enabled by default. Set `GATEWAY_VERIFY_TLS=false` only for trusted self-signed local backends.

## Supported Providers

| Provider | API Base | Notes |
|----------|----------|-------|
| DeepSeek | https://api.deepseek.com | Supports thinking mode |
| GLM | https://open.bigmodel.cn | General passthrough |
| MiniMax | https://api.minimaxi.com | Special temperature handling |
| Ollama | http://localhost:11434 | Local models |
| LM Studio | http://localhost:1234 | Local models |
| Jan | http://localhost:1337 | Local models |
| OpenAI | https://api.openai.com | General passthrough |

## License

MIT
