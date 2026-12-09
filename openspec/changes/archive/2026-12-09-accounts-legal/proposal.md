# Proposal: 注册、登录与法律闭环

## Why

当前只有匿名 JWT，没有可持续的账户。要对外接客户，必须有注册/登录、隐私/服务/退款说明、账户删除与匿名升级；否则用户换设备就丢进度，也没有合规入口。

## What Changes

- 邮箱 + 密码注册/登录；密码只存 scrypt 哈希；邮箱唯一；错误统一，不泄露账号是否存在。
- 匿名账户可「升级绑定邮箱」，保留学习记录；新用户可注册后直接登录。
- 注册必须勾选隐私通知、服务条款、退款条款，并保存版本与时间。
- 新增 `/privacy`、`/terms`、`/refund` 公共页面（未登录可看），明确 MVP 免费、未来付费规则与 AI 内容免责。
- 登录/注册全屏界面；未登录可「先匿名体验」；底部导航仅在登录后出现。
- 账户删除：`DELETE /auth/me`，级联删除用户数据；UI 二次确认。
- `users` 增加 email/password_hash/account_type/legal_acceptances 字段；Alembic `0007`。
- 新增测试：注册重复邮箱、弱密码、未勾选条款、登录错误、匿名升级、删除账户、RLS/隔离。

## Capabilities

### New Capabilities
- `account-auth`: 邮箱注册/登录/匿名升级/登出/删除与密码安全。
- `legal-policies`: 隐私、服务条款、退款说明、接受记录与公开页面。

### Modified Capabilities
无。

## Impact

- 后端：`models.User`、`security.py`、`auth` 路由、迁移 0007、测试。
- 前端：`AppProvider` 增加 guest 状态与 login/register/upgrade/logout/delete；`AuthGate` 全屏登录注册；`/privacy`、`/terms`、`/refund`；`/me` 绑定/退出/删除。
- 不新增外部服务；密码哈希使用 Python 标准库 scrypt。
- 现有匿名 token 继续有效；新浏览器默认进入登录/注册页，可选择匿名体验。
