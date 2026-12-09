# 安全与凭据检查（2026-12-09）

方向变更：**本地开源 + 用户自带 Key（BYO）**。本仓库不再携带任何第三方 API 凭据。

## 1. 结论

| 检查项 | 结果 |
|---|---|
| 源码里有硬编码 Key | ✅ 无（全量正则扫描 0 命中） |
| 文档 / 脚本里有真实 Key | ✅ 无（只有键名与占位） |
| 前端构建产物内联 Key | ✅ 无（`.next` 中 331 个 JS 文件，0 命中） |
| 项目内 `wrangler` 登录凭证 | ✅ 无（wrangler 状态在机器级目录，不属于仓库） |
| 项目内 `backend/.env` 第三方 Key | ✅ 已全部清空（见第 2 节） |
| 机器级 TinyFish 登录 | ⚠️ 仍在 `~/.tinyfish/config.json`（不在本项目内，未动） |
| 机器级 OpenCode 配置 | ⚠️ 仍含 TinyFish MCP 与 Vercel Provider（不在本项目内，未动） |
| 应用自身密钥（`JWT_SECRET`、`ADMIN_TOKEN`） | 保留（本地开发用，属应用配置，不是第三方 API Key） |

## 2. 本次清空的键（值已置空，文件仍保留结构）

`backend/.env`：

- `AI_CONNECTION`：`AI_BASE_URL`、`AI_API_KEY`、`AI_MODEL`
- `CF_ACCOUNT_ID`、`CF_API_TOKEN`
- `VERCEL_API_KEY`、`VERCEL_BASE_URL`、`VERCEL_MODEL`
- `GROQ_API_KEY`、`GROQ_MODEL`
- `TINYFISH_API_KEY`、`SEARCH_API_KEY`
- `SMTP_HOST`、`SMTP_USER`、`SMTP_PASSWORD`、`SMTP_FROM`

同时把运行模式改成：

```env
AI_PROVIDER=offline
SEARCH_PROVIDER=wikipedia
```

并删除 `backend/scripts/test_vercel_free.py`（它会读取本机 OpenCode 的凭据，不符合开源仓库预期）。

## 3. 未改动（按你的要求 / 不属于仓库）

- `wrangler` 的 OAuth 登录状态：`%APPDATA%\xdg.config\.wrangler\config\default.toml`（未读取、未修改、未注销）。
- TinyFish CLI 的机器级配置：`%USERPROFILE%\.tinyfish\config.json`。
- OpenCode 的模型配置：`%USERPROFILE%\.config\opencode\`。

> 这些在仓库 clone 后不会跟着走，所以开源发布不会泄露。要一并删掉，需你另外确认。

## 4. 清空后的可用性验证

- `/api/health`：`provider=offline-engine`、`offline=true`、`database=sqlite`。
- 匿名注册 → 读取 Feed → 删除账户：全部 200。
- 后端测试：78 passed。
- 前端首页：200。

## 5. 已知风险（开源前必须补）

1. **无 Key 时 AI 内容不生成**：只剩离线规则引擎与历史内容。需要「导入自己的 Key」入口。
2. **`ADMIN_TOKEN` 默认值**：`dev-admin-token` 仍是文档里的默认，公网部署必须改。
3. **`.env` 仍是 Key 的落点**：BYO 方案需要更明确的存储位置与掩码显示。
4. **无 `LICENSE` 与 git 仓库初始化**：开源发布前需要。
5. **无速率限制**：本地单机可接受，公网不行。

## 6. 第二轮（可插拔 Provider）修复情况

| 评审问题 | 处理 |
|---|---|
| 配置损坏时静默回退 `.env` | ✅ 改为「损坏即离线」，有测试 |
| 非原子写入 / 半写坏文件 | ✅ 临时文件 + `os.replace` + 进程内锁 |
| Base URL 可打内网/元数据（SSRF） | ✅ 只允许 http(s)，拒绝 userinfo、`169.254.*`、`metadata.*` |
| 错误信息/数据库日志回显 Key | ✅ Provider 层统一 `[REDACTED]`，错误截断 180 字符 |
| probe 可能发多次请求 / 报 500 | ✅ 每个协议最多一次；异常统一转 `ok=false` |
| 跨 Provider 复用旧 Key | ✅ v2 每个 Provider 独立 Key，不再共用 |
| 远程可绕过/占位令牌可用 | ✅ 占位令牌（`dev-admin-token` 等）一律 403 |
| 测试接口可被 CSRF | ✅ 要求 `X-Requested-With: shuaxue` |
| `/api/ai/status` 泄露 key_hint | ✅ 已移除，仅 `/api/providers` 本机返回掩码 |
| 422 回显提交的 Key | ✅ 全局 `RequestValidationError` 处理器去掉 `input` |
| Docker 不持久化本机配置 | ✅ compose 挂 `shuaxue_local_config:/app/data` |
