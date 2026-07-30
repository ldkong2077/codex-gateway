# codex-gateway

`codex-gateway` is a lightweight local gateway that accepts Codex-style Responses API requests and forwards them to OpenAI-compatible Chat Completions providers such as DeepSeek, GLM, MiniMax, Kimi, Qwen, Ollama, LM Studio, and Jan.

## Features

- Web UI for managing model endpoints, API keys, system prompts, and the active model.
- `/v1/responses` proxy endpoint for Codex-compatible clients.
- Responses API to Chat Completions request/response conversion.
- Provider-specific request adapters for common domestic and local model providers.
- Optional gateway authentication for `/api/*` and `/v1/*`.
- Safe public-bind guard: binding to `0.0.0.0` requires `GATEWAY_AUTH_TOKEN` unless explicitly overridden.

## Quick Start

```bash
python3 -m pip install -e ".[dev]"
codex-gateway
```

Open the Web UI:

```text
http://127.0.0.1:8899/
```

Point your client at:

```text
http://127.0.0.1:8899/v1
```

## Docker

Public container binds must use an auth token:

```bash
docker build -t codex-gateway .
docker run --rm -p 8899:8899 \
  -e GATEWAY_AUTH_TOKEN=change-me-long-random-token \
  -v "$HOME/.config/codex-gateway:/root/.config/codex-gateway" \
  codex-gateway
```

For a trusted private environment only, you may set `GATEWAY_ALLOW_INSECURE=true`.

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `GATEWAY_PORT` | `8899` | Web UI and API port. |
| `GATEWAY_HOST` | `127.0.0.1` | Bind host. Docker images default to `0.0.0.0`. |
| `GATEWAY_AUTH_TOKEN` | empty | Optional bearer token for `/api/*` and `/v1/*`. Required for public binds. |
| `GATEWAY_ALLOW_INSECURE` | empty | Set to `true` only to allow public bind without auth in trusted networks. |
| `CODEX_GATEWAY_CONFIG_DIR` | `~/.config/codex-gateway` | Directory for `models.json`. |
| `CODEX_GATEWAY_CONFIG_FILE` | `models.json` under config dir | Full config file path override. |
| `GATEWAY_VERIFY_TLS` | `true` | Disable only for debugging self-signed backends. |
| `GATEWAY_TIMEOUT` | `300` | Total backend request timeout in seconds. |
| `GATEWAY_CONNECT_TIMEOUT` | `30` | Backend connection timeout in seconds. |
| `GATEWAY_HTTP2` | empty | Set to `true` to enable HTTP/2 for backend calls. |

## API Keys

For production, prefer environment variable references in the Web UI:

```text
$DEEPSEEK_API_KEY
env:DEEPSEEK_API_KEY
```

The gateway resolves these references at request time. If you enter raw keys, they are stored in the local config file with owner-only permissions where the platform supports it.

When editing a model, leave the API Key field empty to keep the saved key.

## Development

```bash
python3 -m pip install -e ".[dev]"
python3 -m pytest
python3 -m ruff check .
python3 -m build
```

The CI workflow runs tests on Python 3.10 – 3.13, verifies the wheel build (including static assets), and builds the Docker image.

## Project Structure

```text
codex_gateway/          # source package
  main.py               # FastAPI app, endpoints, proxy, auth
  config.py             # model config store, stats/logs persistence
  converter.py          # Responses API <-> Chat Completions conversion
  schemas.py            # Pydantic request models
  adapters/             # provider-specific adapters (registry pattern)
  static/               # Web UI (index.html / styles.css / app.js)
tests/                  # pytest suite
docs/                   # architecture / security / provider support
main.py                 # thin entry: python main.py
```

See [docs/architecture.md](docs/architecture.md), [docs/security.md](docs/security.md), and [docs/provider-support.md](docs/provider-support.md) for details.

## Supported Scope

The gateway supports the core text and function-call path for Responses API requests. Some Responses-only tools such as hosted web search or code interpreter are skipped because Chat Completions-compatible providers do not expose equivalent portable behavior. Unsupported fields should be treated as best-effort compatibility rather than a complete Responses API implementation.
