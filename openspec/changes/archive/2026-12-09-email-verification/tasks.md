# Tasks: 邮箱验证与找回密码

- [x] 1.1 users 增加 email_verified/email_code_hash/expires/purpose
- [x] 1.2 Alembic 0008 + SQLite 补列
- [x] 1.3 SMTP adapter + dev_code / production 503
- [x] 2.1 注册/升级发送验证码
- [x] 2.2 verify request/confirm
- [x] 2.3 password-reset request/confirm（统一响应）
- [x] 2.4 profile 返回 email_verified
- [x] 3.1 全局验证邮箱横幅 + Dialog
- [x] 3.2 `/forgot-password` 页面 + 登录页入口
- [x] 4.1 pytest 邮箱验证码/重置/未知邮箱
- [x] 4.2 typecheck + build
- [x] 4.3 浏览器注册→验证邮箱闭环
- [x] 4.4 OpenSpec 校验 + 归档
