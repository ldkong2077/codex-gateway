# codex-gateway

A lightweight Codex model gateway that converts Responses API to Chat Completions, enabling Codex to use third-party models like DeepSeek, GLM, and local models like Ollama.

## Features

- **API Format Conversion**: Converts Codex's Responses API to any Chat Completions compatible backend
- **Multiple Providers**: Support for DeepSeek, GLM, MiniMax, Ollama, LM Studio, Jan, and any OpenAI-compatible API
- **Web UI**: Visual model management with one-click switching
- **Lightweight**: No external dependencies beyond FastAPI and httpx

## Architecture

```
Codex (Responses API) → codex-gateway → DeepSeek/GLM/Ollama (Chat Completions API)
```

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Start
python main.py

# Open browser
open http://127.0.0.1:8899
```

## Configuration

### 1. Add a Model

1. Open Web UI at http://127.0.0.1:8899
2. Click "+ Add Model"
3. Select provider (DeepSeek, GLM, Ollama, etc.)
4. Fill in API Key and model name
5. Click Save

### 2. Configure Codex

Add to your Claude Desktop config:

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