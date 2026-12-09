# Spec Delta: 本机自带 Key（local-ai-setup）

## ADDED Requirements

### Requirement: 本机 Key 存储
系统必须（MUST）把用户导入的 Key 只存本机（`backend/local_config.json`），且该文件必须被版本控制忽略。

#### Scenario: 写入本机配置
- **WHEN** 用户在本机设置页保存供应商、模型与 Key
- **THEN** 配置写入本机 JSON 文件
- **AND** 仓库 `.gitignore` 忽略该文件

#### Scenario: 多次保存
- **WHEN** 用户只改模型不改 Key
- **THEN** 已保存的 Key 保留
- **AND** 只更新模型等字段

#### Scenario: 选择离线
- **WHEN** 用户选择离线模式
- **THEN** 磁盘上的 Key 被删除
- **AND** 之后所有生成请求走离线引擎

### Requirement: Key 永不回显
所有接口必须（MUST）只返回 `key_set` 与末尾 4 位提示，不得返回明文 Key。

#### Scenario: 读取设置
- **WHEN** 前端读取 `/api/setup/ai`
- **THEN** 响应不含明文 Key
- **AND** 只含 `key_set` 与 `key_hint`

#### Scenario: 保存失败
- **WHEN** 保存或测试失败
- **THEN** 错误信息不得包含 submitted Key

### Requirement: 连接自测
系统必须（MUST）提供一次最小请求的连通性测试。

#### Scenario: Key 有效
- **WHEN** 用户点「保存并测试」且 Key 有效
- **THEN** 返回 ok、延迟与模型回包片段

#### Scenario: Key 无效
- **WHEN** Key 无效或权限不足
- **THEN** 返回 ok=false、HTTP 状态与截断后的错误
- **AND** 页面显示失败原因，不影响已保存的其他配置

### Requirement: 本机权限限制
设置接口必须（MUST）只允许回环地址访问，非本机请求必须携带管理令牌。

#### Scenario: 本机访问
- **WHEN** 请求来自 127.0.0.1/::1
- **THEN** 允许读写设置

#### Scenario: 远程访问
- **WHEN** 请求来自其他地址且没有 `X-Admin-Token`
- **THEN** 返回 403

### Requirement: 离线可解释
没有可用 Key 时，系统必须（MUST）在界面上明确提示离线模式，而不是让人以为功能坏了。

#### Scenario: 未导入 Key
- **WHEN** `/api/ai/status` 返回离线
- **THEN** 全局横幅显示「离线模式」并提供「导入我的 Key」入口
- **AND** 历史内容仍可浏览

#### Scenario: 配置不完整
- **WHEN** 本机配置缺 Base URL 或 Key
- **THEN** 解析为离线并在状态里说明缺什么
- **AND** 不回退到环境变量里的旧凭据
