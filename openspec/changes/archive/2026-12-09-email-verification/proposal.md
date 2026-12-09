# Proposal: 邮箱验证与找回密码

## Why

注册目前只校验邮箱格式，无法证明用户拥有邮箱，也没有找回密码路径。公开接客户前必须有验证码验证、重置密码与开发/生产分明的邮件发送策略。

## What Changes

- 注册/升级邮箱后发送 6 位验证码；15 分钟有效；数据库只存 SHA-256 哈希。
- 未验证邮箱显示横幅，可重发并确认。
- 忘记密码：邮箱请求验证码（统一响应，不枚举账号），验证码 + 新密码重置。
- 开发环境未配置 SMTP 时，验证码显示在当前页面（`dev_code`）；生产环境未配置 SMTP 直接 503，不假装已发送。
- 新增 `email_verified/email_code_hash/email_code_expires/email_code_purpose`，Alembic `0008`。
- 新增 `/forgot-password` 页面与邮箱验证 Dialog。
- 测试：注册返回 dev code、验证码确认/错误/过期、重置成功、未知邮箱统一响应。

## Capabilities

### New Capabilities
无（扩展现有 `account-auth`）。

### Modified Capabilities
- `account-auth`: 增加邮箱验证码与密码重置要求。

## Impact

- 后端 `models.User`、`email_service.py`、auth 路由、0008 迁移、测试。
- 前端 AppProvider、邮箱验证横幅、`/forgot-password`、AuthGate。
- 环境变量 `SMTP_HOST/PORT/USER/PASSWORD/FROM/TLS`；不新增付费依赖。
