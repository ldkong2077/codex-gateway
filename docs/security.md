# 安全设计

## 网关鉴权

- 设置 `GATEWAY_AUTH_TOKEN` 后，`/api/*` 与 `/v1/*` 全部要求 `Authorization: Bearer <token>` 或 `X-Codex-Gateway-Token` 头。
- token 比较使用 `hmac.compare_digest` 抗时序攻击。
- Web UI 将 token 存于 `sessionStorage`（关闭标签页即失效），收到 401 时提示重新输入。

## 公网绑定保护

- 绑定 `0.0.0.0` / `::` 且未设置 `GATEWAY_AUTH_TOKEN` 时，启动直接失败（`validate_startup_security`）。
- 仅在可信内网中可用 `GATEWAY_ALLOW_INSECURE=true` 显式豁免。
- Docker 镜像默认 `GATEWAY_HOST=0.0.0.0`，因此 **必须** 通过 `-e GATEWAY_AUTH_TOKEN=...` 启动。

## API Key 管理

- 推荐在 Web UI 中填写环境变量引用（`$MY_KEY` 或 `env:MY_KEY`），网关在请求时解析，密钥不落盘。
- 直接填写的 Key 存储于 `models.json`，写入使用临时文件 + `os.replace` 原子替换，权限 `0600`。
- API 返回的 Key 一律脱敏（`sk-a***xyz`）；编辑时留空或提交脱敏值均保留原 Key，防止误覆盖。
- 配置导出（`/api/export`）不包含任何 API Key。

## 错误信息脱敏

- 后端错误文本经 `_safe_error_text` 处理：`Bearer xxx` 与 `sk-...` 模式替换为 `***`，且截断至 200 字符。
- 面向客户端的错误响应只返回通用描述，不透传后端原始报文。

## 其他

- 静态资源仅服务白名单文件（index.html / styles.css / app.js），杜绝路径穿越。
- 所有响应附加 `X-Content-Type-Options: nosniff`、`Referrer-Policy: no-referrer`、`Cache-Control: no-store`。
- 配置文件损坏时自动重命名为 `.corrupt.<时间戳>.bak` 备份，不静默覆盖用户数据。
- 前端所有动态内容经 `escapeHtml` 转义，防 XSS。
