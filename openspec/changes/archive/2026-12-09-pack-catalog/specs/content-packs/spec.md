# Spec Delta: 官方包目录

## ADDED Requirements

### Requirement: 官方包目录
系统必须（MUST）内置一组官方起步包，并提供只读目录接口，让新用户点一下就能看到效果。

#### Scenario: 列出目录
- **WHEN** 客户端请求 `/api/packs/catalog`
- **THEN** 返回每个包的 id、名称、`kind`、作者、许可证与内容数量
- **AND** 目录中无法通过格式校验的包被跳过而不是让接口报错

#### Scenario: 取官方包
- **WHEN** 客户端请求 `/api/packs/catalog/{id}`
- **THEN** 返回完整、可导入的包
- **AND** 未知 id 或非法 id 返回 404

#### Scenario: 一键导入
- **WHEN** 用户在 `/packs` 点击某个官方包的「一键导入」
- **THEN** 该包走与手动导入相同的校验与幂等规则
- **AND** 页面显示新增/更新/跳过数量

### Requirement: 许可证
仓库必须（MUST）包含明确的开源许可证，且包格式必须（MUST）允许声明自己的许可证。

#### Scenario: 仓库许可
- **WHEN** 别人查看仓库
- **THEN** 根目录存在 Apache License 2.0 文本

#### Scenario: 包许可
- **WHEN** 导出或导入一个包
- **THEN** 包内 `license` 字段被保留并在界面展示
