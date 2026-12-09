# local-ai-setup Specification

## Purpose

让使用者在自己电脑上运行刷学、导入自己的模型 Key，并在没有 Key 时清楚看到离线模式；Key 只存本机、永不回显、可随时清除。

## Requirements

### Requirement: 本机 Key 存储
系统必须（MUST）把用户导入的 Provider 与 Key 只存本机（`backend/local_config.json`，v2 结构：`providers[]` + `active_provider_id`），该文件必须被版本控制忽略，并支持从旧版单 Provider 结构自动迁移。

#### Scenario: 写入本机配置
- **WHEN** 用户在本机设置页新增或修改 Provider
- **THEN** 配置以原子方式写入本机 JSON 文件
- **AND** 仓库 `.gitignore` 忽略该文件

#### Scenario: 多次保存
- **WHEN** 用户只改模型或名称，不填 Key
- **THEN** 已保存的 Key 保留
- **AND** 只更新模型等字段

#### Scenario: 选择离线
- **WHEN** 用户新增或启用离线 Provider
- **THEN** 生成请求走离线引擎
- **AND** 其他 Provider 的 Key 不会因为切换而被删

#### Scenario: 旧配置迁移
- **WHEN** 读到旧版 `{"ai": {...}}` 结构
- **THEN** 自动转换成 v2 单 Provider 配置
- **AND** 迁移失败时保持可读并提示重新导入

### Requirement: Key 永不回显
所有接口必须（MUST）只返回 `key_set` 与末尾 4 位提示，不得返回明文 Key。

#### Scenario: 读取设置
- **WHEN** 前端读取 `/api/providers`
- **THEN** 响应不含明文 Key
- **AND** 每个 Provider 只含 `key_set` 与 `key_hint`

#### Scenario: 保存失败
- **WHEN** 保存或测试失败
- **THEN** 错误信息不得包含 submitted Key
- **AND** 校验失败（422）也不回显提交值

### Requirement: 连接自测
系统必须（MUST）为每个 Provider 提供一次最小请求的连通性测试。

#### Scenario: Key 有效
- **WHEN** 用户对某个 Provider 点「测试」且配置有效
- **THEN** 返回 ok、延迟与模型回包片段
- **AND** 只发起一次请求

#### Scenario: Key 无效
- **WHEN** Key 无效、超时、网络不通或模型不存在
- **THEN** 返回 ok=false、归一化错误类型与脱敏说明
- **AND** 页面显示失败原因，不影响已保存的其他 Provider

### Requirement: 本机权限限制
Provider 管理接口必须（MUST）默认只允许回环地址访问；非本机请求必须携带真实（非占位默认值）的管理令牌。无请求体的测试接口必须（MUST）要求自定义请求头以规避 CSRF。

#### Scenario: 本机访问
- **WHEN** 请求来自 127.0.0.1/::1
- **THEN** 允许读写 Provider 配置

#### Scenario: 远程访问
- **WHEN** 请求来自其他地址且没有有效 `X-Admin-Token`
- **THEN** 返回 403
- **AND** 使用文档里的占位令牌同样返回 403

#### Scenario: 测试接口
- **WHEN** 调用测试接口但缺少 `X-Requested-With: shuaxue`
- **THEN** 返回 400，不触发任何上游请求

### Requirement: 离线可解释
没有可用 Provider 时，系统必须（MUST）在界面上明确提示离线模式，并区分「没有配置」「配置损坏」「配置不完整」。

#### Scenario: 未导入 Key
- **WHEN** `/api/ai/status` 返回离线且本机没有 Provider
- **THEN** 全局横幅显示「离线模式」并提供「导入我的 Key」入口
- **AND** 历史内容仍可浏览

#### Scenario: 配置不完整
- **WHEN** 本机配置缺 Base URL 或 Key
- **THEN** 解析为离线并在状态里说明缺什么
- **AND** 不回退到环境变量里的旧凭据

#### Scenario: 配置损坏
- **WHEN** 本机配置文件存在但无法解析
- **THEN** 状态显示「配置损坏」并给修复提示
- **AND** 绝不静默回退到环境变量里的旧凭据
