# Design: 本机自带 Key

## Decisions

- **存储位置**：`backend/local_config.json`，结构 `{"ai": {provider, base_url, model, api_key, account_id, updated_at}}`。
  理由：仓库已 gitignore `.env`，但 `.env` 是「开发者配置」，而这个文件是「用户资产」；
  分开后用户清 Key 不会破坏应用自身的 `JWT_SECRET`。
- **优先级**：本机配置 > `.env` > 离线。存在本机配置但不完整 → 明确离线（避免「我以为在用我的 Key，
  其实在用别人的旧 Key」）。
- **不重启生效**：`resolve_provider()` 每次调用都读文件（文件极小），保存后立刻生效，不需要重启后端。
- **权限**：设置接口只允许回环地址；远程必须 `X-Admin-Token`。因为接口会把凭据写到磁盘。
- **不回显**：`public_view()` 只输出 `key_set` 与 `…` + 后 4 位。错误信息截断 180 字符。
- **测试请求**：`ai.probe()` 用 `max_tokens=24`、`temperature=0`、gpt-oss 加 `reasoning_effort=low`，
  失败也只用一次请求，不重试，避免用户额度被烧。
- **供应商预设**：`PROVIDER_PRESETS` 同时服务 `.env` 路径和设置页，避免两套默认值漂移。
  Cloudflare 特殊：用 Account ID 拼 Base URL（`/accounts/{id}/ai/v1`）。

## Alternatives considered

- 直接写 `.env`：实现简单，但需要重启进程，且用户「清除」会误删应用密钥。放弃。
- 存浏览器 localStorage：Key 必须发到后端才能调用模型，存前端只是多一份泄露面。放弃。
- 数据库表存 Key：多用户场景更合适，但本地开源是单机单用户；数据库还会被备份/导出。放弃。

## Risks

- 文件权限：Windows 上 `os.chmod(0o600)` 能力有限，靠「只在本机 + gitignore」兜底；文档写明。
- 设置页无登录也能用（本机）：这是刻意的，否则新用户要先建账号才能填 Key。远程被令牌挡住。
- 明文落盘：与 `.env` 同级风险；开源场景下属于用户自己的机器。
- 未做：Key 轮换提醒、按供应商限额校验、多 Key 池。

## Testing

- `tests/test_local_setup.py`：16 条，覆盖存储/掩码/保留旧 Key/离线清除/400 校验/403 远程/状态来源/probe 离线。
- 浏览器闭环：`/setup` → 粘贴无效 Key → 保存并测试显示 401 → 清除 → 回到离线 + 横幅出现。
