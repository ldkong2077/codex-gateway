FROM python:3.11-slim

WORKDIR /app

COPY pyproject.toml README.md LICENSE ./
COPY codex_gateway ./codex_gateway
COPY main.py ./

RUN pip install --no-cache-dir .

ENV GATEWAY_PORT=8899
ENV GATEWAY_HOST=0.0.0.0

# SECURITY: binding to 0.0.0.0 REQUIRES an auth token, otherwise startup fails.
# Run with:  docker run -e GATEWAY_AUTH_TOKEN=<your-secret> -p 8899:8899 codex-gateway
# ENV GATEWAY_AUTH_TOKEN=change-me

EXPOSE 8899

CMD ["codex-gateway"]
