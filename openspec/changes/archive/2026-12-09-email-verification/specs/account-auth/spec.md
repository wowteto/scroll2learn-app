# Spec Delta: 账户与认证（邮箱验证/重置）

## ADDED Requirements

### Requirement: 邮箱验证码
注册或匿名升级为邮箱账户后，系统必须（MUST）生成 6 位验证码，15 分钟内有效，数据库只保存哈希。

#### Scenario: 注册发送验证码
- **WHEN** 用户注册成功
- **THEN** 账户 `email_verified=false`
- **AND** 生成验证码；开发环境未配置 SMTP 时返回 `dev_code`
- **AND** 生产环境未配置 SMTP 时返回 503

#### Scenario: 验证成功
- **WHEN** 用户提交正确的 6 位验证码
- **THEN** `email_verified=true`，清空验证码
- **AND** 错误或过期返回 400

### Requirement: 验证码重发
已登录的邮箱账户必须（MUST）能重发验证码；已验证账户不得重复发送。

#### Scenario: 重发
- **WHEN** 用户点击重发
- **THEN** 旧验证码失效，新验证码落地
- **AND** 已验证账户返回 400

### Requirement: 找回密码
系统必须（MUST）支持邮箱请求重置验证码，并用验证码设置新密码。

#### Scenario: 请求重置
- **WHEN** 任意邮箱请求重置
- **THEN** 统一返回「如果邮箱存在已发送」
- **AND** 不透露邮箱是否注册；开发模式仅对存在的邮箱返回 `dev_code`

#### Scenario: 重置成功
- **WHEN** 正确验证码 + 至少 8 位新密码
- **THEN** 更新 scrypt 哈希，旧密码立即失效
- **AND** 验证码被消费，邮箱标记已验证

### Requirement: 验证码安全
验证码必须（MUST）只存哈希、限制用途、15 分钟过期、一次消费；生产环境不得把验证码返回给前端。

#### Scenario: 生产环境
- **WHEN** `environment=production` 且未配置 SMTP
- **THEN** 注册/验证请求返回 503
- **AND** 不返回验证码

#### Scenario: 用途隔离
- **WHEN** 验证码用途为 reset_password
- **THEN** 不能用于 verify_email
- **AND** 反之亦然

### Requirement: 邮箱验证 UI
未验证邮箱账户必须（MUST）看到验证横幅与验证码 Dialog；登录页必须（MUST）提供忘记密码入口与公开重置页。

#### Scenario: 未验证账户
- **WHEN** 用户进入应用
- **THEN** 顶部显示「邮箱还未验证」
- **AND** 可发送/输入验证码

#### Scenario: 忘记密码
- **WHEN** 用户打开 `/forgot-password`
- **THEN** 未登录也可访问
- **AND** 完成验证码 + 新密码流程
