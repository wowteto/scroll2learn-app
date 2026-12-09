# Design: 邮箱验证与找回密码

## Decisions

- 验证码 6 位数字，`secrets.randbelow` 生成；只存 SHA-256；15 分钟；`email_code_purpose` 区分 verify/reset。
- `email_verified` 默认 true（匿名/旧账户），新邮箱账户注册时 false。
- SMTP 通过环境变量；未配置时：
  - development → `dev_code` 返回当前页面，明确标注「开发模式验证码」；
  - production → 503，绝不把码返回前端。
- 找回密码请求统一响应，避免枚举；只有存在的邮箱才生成码（开发模式会显示码，可能暴露存在性，仅限开发）。
- 重置成功后 `email_verified=true`（证明邮箱控制权）。
- 前端：
  - `EmailVerificationBanner` 全局横幅 + Dialog；
  - `/forgot-password` 公共页（guest 可访问）；
  - AuthGate 登录页加「忘记密码？」。
- 未做：发送频率限制、邮箱验证码尝试次数限制、SMTP 退信处理（列入下一阶段）。

## Risks

- [开发模式泄露码] → 仅 development 且无 SMTP；生产 503；UI 明确开发模式。
- [无速率限制] → 后续加 Redis/内存限流；当前 MVP 风险标注。
- [SMTP 未配置] → 生产阻止注册验证，避免假装发送。
- [邮箱枚举] → 请求重置统一文案；开发模式例外。
