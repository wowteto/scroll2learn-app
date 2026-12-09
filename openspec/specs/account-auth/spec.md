# account-auth Specification

## Purpose

提供可长期使用的邮箱账户，同时保留匿名体验，并保证密码、邮箱与账户操作的输入校验和错误处理安全。匿名用户可升级保留进度，登录用户可删除账户并级联删除私人数据。

## Requirements

### Requirement: 邮箱注册
系统必须（MUST）允许用邮箱、密码、显示名称注册；注册必须接受隐私、服务与退款条款。

#### Scenario: 成功注册
- **WHEN** 用户提交合法邮箱、至少 8 位密码、显示名称并勾选三项条款
- **THEN** 创建账户并返回 JWT
- **AND** 返回的用户资料不含密码哈希

#### Scenario: 重复邮箱
- **WHEN** 邮箱已注册
- **THEN** 返回 409 与可读提示
- **AND** 不创建第二个账户

#### Scenario: 未接受条款
- **WHEN** 任一必选条款未勾选
- **THEN** 返回 400，不创建账户

#### Scenario: 弱密码
- **WHEN** 密码少于 8 位
- **THEN** 返回 400 并说明要求

### Requirement: 邮箱登录
系统必须（MUST）支持邮箱 + 密码登录，并对错误统一提示，避免枚举账号。

#### Scenario: 正确登录
- **WHEN** 邮箱与密码匹配
- **THEN** 返回 JWT 与当前用户资料

#### Scenario: 错误登录
- **WHEN** 邮箱不存在或密码错误
- **THEN** 统一返回 401「邮箱或密码不正确」
- **AND** 不透露邮箱是否存在

### Requirement: 匿名账户升级
匿名用户必须（MUST）能绑定邮箱和密码，保留现有学习记录、评论、记忆与教材。

#### Scenario: 升级成功
- **WHEN** 匿名用户提交未被占用的邮箱、合法密码并接受条款
- **THEN** 同一 user_id 变为邮箱账户
- **AND** 原有学习数据不丢失

#### Scenario: 邮箱已占用
- **WHEN** 升级邮箱已被其他账户使用
- **THEN** 返回 409，匿名数据保持不变

### Requirement: 密码与会话安全
密码必须（MUST）以 scrypt 加盐哈希存储；JWT 只含 user_id 与过期时间；任何接口不得返回哈希。

#### Scenario: 数据检查
- **WHEN** 查询用户资料或数据库
- **THEN** 不出现明文密码
- **AND** 密码哈希不通过 API 返回

#### Scenario: 退出
- **WHEN** 用户退出
- **THEN** 前端清除 token
- **AND** 受保护接口不再接受旧 token（按 JWT 过期）

### Requirement: 账户删除
登录用户必须（MUST）能删除自己的账户，级联删除其私人数据。

#### Scenario: 删除账户
- **WHEN** 用户确认删除
- **THEN** 删除用户及其资料、评论、学习事件、记忆、教材等
- **AND** 返回成功，前端回到登录页

### Requirement: 匿名仍可用
系统必须（MUST）保留「先匿名体验」，不强迫注册。

#### Scenario: 匿名入口
- **WHEN** 用户在登录页点「先匿名体验」
- **THEN** 创建匿名账户并进入 Feed
- **AND** 后续可升级为邮箱账户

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
