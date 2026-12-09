# Design: 账户、法律页面与容量

## Context

当前 `users` 只有 handle/role/is_anonymous；AppProvider 无 token 时自动创建匿名账户，没有注册/登录入口。要接客户，必须有可恢复账户与合规页面，同时保留低摩擦匿名体验。

## Goals / Non-Goals

**Goals：**
- 邮箱注册/登录、匿名升级、退出、删除账户。
- 隐私/服务/退款页面与条款接受记录。
- 不泄露密码、邮箱、Key；错误统一。
- 登录页/注册页完成闭环。
- 给出诚实容量估计，不承诺未压测的数字。

**Non-Goals：**
- 不做短信/邮箱验证码、第三方 OAuth、找回密码邮件（MVP 后续）。
- 不做支付；退款页明确当前免费。
- 不做企业 SSO。
- 不做正式法律审核。

## Decisions

### D1. 账户字段放在 users
`users` 增加：
```
email VARCHAR(255) NULL UNIQUE
password_hash TEXT NULL
account_type VARCHAR(16) default anonymous  # anonymous/email
legal_acceptances JSON default {}
```
- 匿名用户 email/hash 为空；升级时写入同一 user_id，数据不迁移。
- 邮箱统一小写 trim；唯一索引；重复返回 409。
- 备选：独立 credentials 表。放弃原因：登录需要未认证查询，RLS/权限更复杂；MVP 先在 users 内，并在文档标注生产应拆分/加密。
- `users.email` 只返回给本人，不出现在评论作者或公开资料。
- 密码使用标准库 `hashlib.scrypt`（N=2^14, r=8, p=1）加 16 字节随机盐；格式 `scrypt$16384$8$1$salt$hash`；`hmac.compare_digest` 验证。

### D2. Auth API
- `POST /auth/register`: email/password/display_name/accept_privacy/accept_terms/accept_refund。
- `POST /auth/login`: email/password。
- `POST /auth/upgrade`: 当前匿名用户 + email/password + 条款，保留 user_id。
- `DELETE /auth/me`: 删除当前用户（级联）。
- 错误：
  - 400 输入/条款；
  - 401 登录统一错误；
  - 409 邮箱重复。
- 注册/登录成功返回 `access_token` + `profile_payload`（含 email/account_type，绝不包含 hash）。
- 匿名入口保持 `POST /auth/anonymous`。

### D3. 前端 guest 状态
- AppProvider 启动：有 token 调 `/auth/me`；没有 token 进入 `guest`，不再自动匿名。
- AppShell：
  - `guest` → 全屏 `<AuthGate />`（登录/注册 tabs + 先匿名体验）。
  - 法律路径 `/privacy` `/terms` `/refund` 在 guest 下仍显示页面。
- AuthGate 成功后写入 token、`status=ready`。
- 旧 token 401 → 清除并回 guest。
- `/me`：匿名显示「绑定邮箱保存进度」；邮箱账户显示邮箱、退出、删除账户。

### D4. 法律页面
- 三个独立页面，纯静态、无登录要求。
- 内容覆盖：
  - 隐私：匿名 ID、邮箱（如注册）、学习事件、刷动信号、教材、评论、AI 调用；用途；保存；删除；不售卖数据；模型供应商处理。
  - 条款：可接受使用、AI 内容不保证正确、教材版权由用户负责、禁止滥用。
  - 退款：当前 MVP 免费、无自动扣费；若未来订阅：7 天未使用可退、已使用按比例、联系渠道；正式上线前法律审核。
- 注册勾选保存 `legal_acceptances`：
```json
{"privacy":"2026-12-09","terms":"2026-12-09","refund":"2026-12-09","accepted_at":"..."}
```
- 版本常量在 `app/legal.py`。

### D5. 容量（诚实估计，未压测）
| 环境 | 注册用户 | 同时在线 | 主要瓶颈 |
|---|---|---|---|
| 本机 SQLite + 1 uvicorn | 10–50（测试） | 5–15 | 单进程 + SQLite 写锁 |
| Postgres + 2–4 uvicorn workers | 500–2000 | 30–80 | DB 连接、AI 并发 |
| 加 Redis/队列/多实例 | 数千–上万 | 100+ | 模型并发、成本、搜索配额 |
- 未跑真实压测，以上是工程估计；上线前用 k6/locust 压 feed/auth，不压 AI。
- AI 侧：CF Workers AI 受账户并发/neurons 限制；TinyFish Search 30 req/min/人、12k/day 免费；付费 automation 才计费。
- 结论：**现在不能直接对外接大量客户；先部署 Postgres + 压测。**

### D6. 迁移
- Alembic `0007_accounts`：加 email/password_hash/account_type/legal_acceptances + unique index。
- SQLite 启动补列；unique index `CREATE UNIQUE INDEX IF NOT EXISTS ix_users_email ON users(email)`.
- 旧匿名用户不受影响。

## Risks / Trade-offs

- [邮箱/密码哈希在 users 表] → 应用层不返回；生产建议独立凭据表 + 加密/密钥管理。
- [无邮箱验证] → 可能注册他人邮箱；MVP 标注，后续加验证码。
- [无密码找回] → 明确后续支持，不假装已有。
- [法律文本非法律意见] → 页面标注模板，上线前请专业审核。
- [容量估计非承诺] → README 标注未压测。
- [AI 成本] → 注册不送付费额度；预算与降级不变。

## Migration Plan

1. 0007 迁移 + SQLite 补列/索引。
2. 旧匿名 token 继续有效。
3. 新 guest 流程上线；现有用户可在 `/me` 升级。
4. 回滚：删列/索引；前端 guest 可回退到自动匿名。
