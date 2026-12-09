# Proposal: 本地开源 + 用户自带 Key（BYO）

## Why

方向从「我提供云服务 + 内置云厂商 Key」改为「本地开源，用户自己导入 API Key」。
仓库不能再携带任何第三方凭据；同时没有 Key 的用户必须能看懂「现在是离线模式」，
有 Key 的用户必须能在网页里粘贴、验证、清除，不需要改文件或重启。

## What Changes

- 新增本机配置存储 `backend/local_config.json`（已 gitignore），只存用户自己的 Key。
- 新增 `/api/setup/ai`（读/写/清）与 `/api/setup/ai/test`（一次最小请求验证）。
  - 只允许本机回环地址访问；非本机必须带 `X-Admin-Token`。
  - 响应永不返回明文 Key，只返回 `key_set` 与末尾 4 位。
- `resolve_provider()` 优先读本机配置：有配置但不完整时明确离线，不偷偷用 `.env`。
- 新增 `/setup` 页面：选供应商（Groq / Cloudflare / DeepSeek / 通义千问 / 任意 OpenAI 兼容 / 离线）、
  粘贴 Key、选模型、保存并测试、清除我的 Key。
- 全局离线横幅：`/ai/status` 为离线时提示「导入我的 Key」，并提供入口。
- 清空仓库内所有第三方 Key（Cloudflare / Vercel / Groq / TinyFish / SMTP），默认 `AI_PROVIDER=offline`。
- 删除会读取个人机器配置的脚本；`.gitignore` 补 `local_config.json`、`*.key`、`*.pem`、`.wrangler/`。

## Capabilities

### New Capabilities
- `local-ai-setup`：本机自带 Key 的存储、验证、清除与离线提示。

### Modified Capabilities
- `web-grounding` / `platform-ops`：仅默认值变化（`SEARCH_PROVIDER=wikipedia`、`AI_PROVIDER=offline`），无行为变更。

## Impact

- 后端：`app/local_settings.py`、`app/routers/setup.py`、`app/services/ai.py`、`app/routers/ai.py`、`app/main.py`、`app/config.py`、`tests/conftest.py`、`tests/test_local_setup.py`。
- 前端：`app/setup/page.tsx`、`components/setup/ai-status-banner.tsx`、`components/layout/app-shell.tsx`。
- 部署：`backend/.env` 凭据清空；`docs/SECURITY-CHECK.md` 记录审计结论。
