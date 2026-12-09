# Proposal: 可插拔 AI Provider 架构

## Why

上一版只有「一个 Provider + 一堆按供应商写死的分支」，加新供应商要改核心代码；
用户也只能配一个 Key，换模型要覆盖旧配置。现在要求：
**Provider 可插拔、第一版支持 OpenAI 兼容 / Anthropic / Ollama、多 Provider 管理、
自定义 Base URL/Key/模型、连接测试、请求超时、错误处理、模型切换，密钥只在服务端。**

## What Changes

- 新增 `app/providers/` 抽象层：`BaseProvider`（chat / stream / probe）+ 三个实现：
  - `OpenAICompatProvider`：任何 `/chat/completions` 兼容服务
  - `AnthropicProvider`：Anthropic Messages API（`/v1/messages`，`x-api-key` + `anthropic-version`）
  - `OllamaProvider`：本地 `/api/chat`，可选 Key，支持 `/api/tags` 列模型
  - `OfflineProvider`：不联网的兜底
- 多 Provider 管理：本机 `local_config.json` 升级为 v2（`providers[]` + `active_provider_id`），
  CRUD、启用/停用、切换当前 Provider、切换模型、迁移旧版单 Provider 配置。
- 新 API：`/api/providers`（列表/新增/修改/删除/启用/测试/模型列表）。
- 请求超时：每个 Provider 独立设置（5–180 秒），默认 45 秒。
- 错误归一化：`auth / rate_limit / timeout / network / model_not_found / bad_request / server / empty / unknown`，
  错误文本脱敏（绝不回显 Key），最多一次连接测试请求。
- 安全：Key 只在服务端文件；接口只返回 `key_set` + 末尾 4 位；设置接口仅本机或真实管理令牌；
  Base URL 校验（拒绝非 http(s)、userinfo、云元数据/链路本地地址）；错误响应不回显提交值。
- 合规：只接官方 API；不抓取网页登录 Cookie/Session、不绕过供应商订阅限制。

## Capabilities

### New Capabilities
- `ai-providers`：Provider 抽象、多 Provider 管理、连接测试、超时与错误处理、模型切换。

### Modified Capabilities
- `local-ai-setup`：存储由「单 Provider」升级为「多 Provider」；接口由 `/api/setup/ai` 改为 `/api/providers`；
  离线提示区分「没有 Key」「配置损坏」「Provider 不完整」。

## Impact

- 后端：`app/providers/*`、`app/local_settings.py`、`app/routers/providers.py`、`app/services/ai.py`、
  `app/deps.py`、`app/routers/ai.py`、`app/main.py`；删除 `app/routers/setup.py`。
- 前端：`app/setup/page.tsx` 重写为多 Provider 管理；`components/auth/auth-gate.tsx` 增加入口。
- 测试：`tests/test_providers.py`（MockTransport 验证三种协议）、`tests/test_providers_api.py`（管理/安全）、
  `tests/conftest.py` 每例清理本机配置。
