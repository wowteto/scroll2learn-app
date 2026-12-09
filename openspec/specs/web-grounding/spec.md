# web-grounding Specification

## Purpose

提供一个可替换的联网检索层，返回真实网页标题、URL 与摘要，使生成内容可以引用检索结果而不是模型记忆，并在没有结果时明确降级。

## Requirements

### Requirement: 可替换检索 Provider
系统必须（MUST）通过统一接口支持至少一种免 Key 检索（维基百科）和可选的 Tavily/Brave/Serper，Provider 由环境变量选择。

#### Scenario: 默认维基
- **WHEN** `SEARCH_PROVIDER=wikipedia`
- **THEN** 检索中文维基并返回标题、URL、摘要
- **AND** 不需要 API Key

#### Scenario: 商业搜索
- **WHEN** 选择 tavily/brave/serper 且配置 Key
- **THEN** 返回对应真实结果
- **AND** Key 只从后端环境变量读取

#### Scenario: 未配置 Key
- **WHEN** 选择商业 Provider 但没有 Key
- **THEN** 返回明确错误，不回退到伪造结果

### Requirement: 真实检索结果
检索结果必须（MUST）包含真实 URL 与非空摘要；不得用模型生成假 URL 冒充搜索结果。

#### Scenario: 返回结果
- **WHEN** 查询有结果
- **THEN** 每条包含 title、url、snippet、provider
- **AND** URL 来自 Provider 响应

#### Scenario: 无结果
- **WHEN** 查询没有匹配
- **THEN** 返回空列表与明确提示
- **AND** 不编造来源

### Requirement: 生成只引用检索来源
联网生成必须（MUST）只允许引用检索结果中的 URL；模型新增的来源一律丢弃。

#### Scenario: 模型新增假来源
- **WHEN** 生成结果包含检索结果之外的 URL
- **THEN** 该来源被移除
- **AND** 记录一次来源约束命中

#### Scenario: 没有检索结果
- **WHEN** 生成前检索为空
- **THEN** 不生成带来源的帖子
- **AND** 明确标注「未联网核验」

### Requirement: 管理检索测试
管理员必须（MUST）能输入查询并看到真实联网结果，用于检查检索质量。

#### Scenario: 检索面板
- **WHEN** 管理员输入「进程 线程」
- **THEN** 返回真实结果列表
- **AND** 显示 Provider 与 URL
