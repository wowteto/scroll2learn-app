# content-packs Specification

## Purpose

让人格与知识主题能以纯 JSON 包的形式导出、分享、导入，从而在本地开源模式下形成可贡献、可 fork 的内容生态。

## Requirements

### Requirement: 包格式
系统必须（MUST）定义并接受 `shuaxue-pack` v1 纯 JSON 格式，支持 `persona` 与 `topic` 两种 `kind`。

#### Scenario: 合法包
- **WHEN** 提交 `format=shuaxue-pack`、`version=1`、`kind=persona|topic` 且 `data` 为对象
- **THEN** 通过校验

#### Scenario: 非法包
- **WHEN** `format` 不符、`version` 不是 1、`kind` 未知或缺少 `data`
- **THEN** 返回 400 并说明具体原因
- **AND** 不写入任何数据

### Requirement: 幂等导入
导入必须（MUST）可重复执行：人格按 `key`、节点按 `slug`、卡片按「标题 + 领域」去重。

#### Scenario: 重复导入人格包
- **WHEN** 同一个包导入两次
- **THEN** 第二次 `created=0`、`skipped` 计数增加
- **AND** 不产生重复人格

#### Scenario: 覆盖同名
- **WHEN** 显式请求 `overwrite=true` 且 `key` 已存在
- **THEN** 更新该人格的名称、emoji、style、system_prompt

#### Scenario: 重复导入知识包
- **WHEN** 同一个知识包导入两次
- **THEN** 节点被更新而不是重复创建
- **AND** 卡片不被重复创建

### Requirement: 导入校验
系统必须（MUST）限制字段长度与数量，并拒绝可疑内容。

#### Scenario: 数量上限
- **WHEN** 包内人格超过 50、节点超过 200、关系超过 400 或卡片超过 100
- **THEN** 返回 400

#### Scenario: 字段非法
- **WHEN** `persona.key`/`node.slug` 不符合小写字母数字规则，或 prompt 超过 4000 字符
- **THEN** 返回 400，指出是哪个字段

#### Scenario: 来源链接
- **WHEN** 卡片来源 `url` 不是 http(s)
- **THEN** 该来源被跳过
- **AND** 卡片仍可导入

### Requirement: 导入来源可追溯
导入的卡片必须（MUST）记录来源包，且来源默认标记为未核验。

#### Scenario: 卡片溯源
- **WHEN** 知识包中的卡片被导入
- **THEN** 卡片 `provider` 为 `pack:<包名>`
- **AND** 卡片状态为已发布、可见性为公开

#### Scenario: 来源核验
- **WHEN** 卡片带来源链接被导入
- **THEN** 来源 `verification_status=unverified`
- **AND** 不在导入时声称链接已验证

### Requirement: 导出隐私边界
导出必须（MUST）只包含公开内容，不得包含任何密钥、用户信息或私人教材卡片。

#### Scenario: 导出人格
- **WHEN** 导出 `kind=persona`
- **THEN** 只包含人格字段
- **AND** 响应中不出现 `api_key`、`bearer`、本机配置路径等字样

#### Scenario: 导出知识
- **WHEN** 导出 `kind=topic`
- **THEN** 只包含公开且已发布的卡片
- **AND** 私有卡片（教材衍生）不出现在包中

### Requirement: 导入权限
导入写入内容，必须（MUST）与 Provider 设置同级：仅本机回环地址或真实管理令牌。

#### Scenario: 本机导入
- **WHEN** 请求来自 127.0.0.1/::1
- **THEN** 允许导入

#### Scenario: 远程导入
- **WHEN** 请求来自其他地址且没有真实管理令牌
- **THEN** 返回 403

### Requirement: 包界面
系统必须（MUST）提供包管理界面，支持导出下载、文件/粘贴导入、覆盖开关与结果统计。

#### Scenario: 导入成功
- **WHEN** 用户导入一个合法包
- **THEN** 页面显示新增/更新/跳过数量
- **AND** 库存统计随之更新

#### Scenario: 格式错误
- **WHEN** 粘贴的文本不是合法 JSON 或包格式不符
- **THEN** 页面显示可读错误，不清空已粘贴内容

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
