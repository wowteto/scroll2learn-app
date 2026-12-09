# Tasks: 注册、登录与法律闭环

## 1. 数据与密码
- [x] 1.1 `users` 增加 email/password_hash/account_type/legal_acceptances
- [x] 1.2 Alembic `0007_accounts` + 唯一索引
- [x] 1.3 SQLite 补列 + 唯一索引
- [x] 1.4 scrypt 哈希/验证 + 不返回哈希

## 2. Auth API
- [x] 2.1 `POST /auth/register`（校验/条款/重复邮箱）
- [x] 2.2 `POST /auth/login`（统一错误）
- [x] 2.3 `POST /auth/upgrade`（匿名保留数据）
- [x] 2.4 `DELETE /auth/me`（级联删除）
- [x] 2.5 profile_payload 返回 email/account_type，不含 hash
- [x] 2.6 测试：弱密码/重复/未勾选/错误登录/升级/删除

## 3. 前端认证
- [x] 3.1 AppProvider guest 状态 + login/register/anonymous/upgrade/logout/delete
- [x] 3.2 AuthGate 登录/注册 tabs、先匿名体验、条款链接
- [x] 3.3 AppShell guest 拦截；法律路径放行
- [x] 3.4 `/me` 绑定邮箱、退出、删除账户
- [x] 3.5 错误/加载/成功状态

## 4. 法律页面
- [x] 4.1 `/privacy` 隐私通知
- [x] 4.2 `/terms` 服务条款
- [x] 4.3 `/refund` 退款条款（MVP 免费）
- [x] 4.4 注册页链接 + 三个 checkbox
- [x] 4.5 条款版本/时间保存

## 5. 容量与验证
- [x] 5.1 容量表写进 README（本机/生产/瓶颈）
- [x] 5.2 pytest 全通过
- [x] 5.3 typecheck + build
- [x] 5.4 浏览器：注册→退出→登录→匿名→升级→删除
- [x] 5.5 390px 移动端
- [x] 5.6 OpenSpec 校验 + 归档
