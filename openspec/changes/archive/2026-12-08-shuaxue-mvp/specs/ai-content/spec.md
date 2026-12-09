# Spec Delta: AI 内容与人格

## Purpose

用可替换的模型适配层与集中管理的 Prompt，生成有趣且可核查的知识内容，并让 AI 人格以明确身份参与讨论。

## ADDED Requirements

### Requirement: 可替换的 AI Provider
系统必须（MUST）通过统一适配器调用模型，支持 OpenAI-compatible 接口（OpenAI、DeepSeek、Qwen、Cloudflare Workers AI），且供应商不得硬编码在业务代码中。

#### Scenario: 切换供应商
- **WHEN** 管理员更改环境变量中的 base URL、API Key 与模型名
- **THEN** 后续调用使用新配置，无需修改前端或业务代码

#### Scenario: 缺少 API Key
- **WHEN** 环境未配置任何模型密钥
- **THEN** 系统进入明确标注的「离线引擎」模式，仍可生成种子内容与人格回复
- **AND** 不把离线结果伪装成真实模型输出

### Requirement: 任务级模型路由
不同任务必须（MUST）可配置不同模型与参数（标题/标签、普通帖子、复杂解释、讨论、评估）。

#### Scenario: 低成本任务
- **WHEN** 生成标题或标签
- **THEN** 使用配置的低成本模型与较低 max tokens

#### Scenario: 复杂讨论
- **WHEN** 生成多轮辩论或总结
- **THEN** 使用配置的高质量模型，并限制最大上下文

### Requirement: 结构化输出与校验
需要 JSON 的生成任务必须（MUST）进行 schema 校验；校验失败必须（MUST）重试或降级，不能把坏数据写入数据库。

#### Scenario: 首次输出不合法
- **WHEN** 模型返回缺少必填字段的 JSON
- **THEN** 系统重试一次
- **AND** 仍失败时使用安全降级结果并记录失败原因

### Requirement: AI 身份强制标注
所有 AI 作者、AI 评论、AI 总结必须（MUST）明确标记为 AI，并提供模型/人格标识，不得伪装真人。

#### Scenario: AI 作者
- **WHEN** 帖子由 AI 生成
- **THEN** 卡片与详情显示「AI 博主」标识

#### Scenario: AI 评论
- **WHEN** AI 人格发表评论
- **THEN** 评论显示人格名称、AI 标识与生成方式

### Requirement: 五种 AI 人格
系统必须（MUST）提供萌新、学霸、怀疑者、老师、实践派五种人格，并允许用户启用/停用与调整语气。

#### Scenario: 人格差异
- **WHEN** 同一帖子触发多个 AI 回复
- **THEN** 至少 2 个、至多 4 个不同人格参与
- **AND** 回复分别体现提问、严谨解释、反例质疑、体系总结、现实应用中的不同视角

#### Scenario: 避免机械重复
- **WHEN** 生成多条人格回复
- **THEN** 不得出现实质内容相同的重复回复
- **AND** 不得为制造冲突传播错误信息

### Requirement: 用户评论触发 AI 讨论
用户发表评论后，系统必须（MUST）基于帖子、用户评论与人格配置生成 AI 回复，并允许继续追问与 @ 指定人格。

#### Scenario: 普通评论
- **WHEN** 用户发表一条评论
- **THEN** 系统在后台生成 2-4 条不同人格回复并持久化
- **AND** 前端可轮询或流式看到回复

#### Scenario: @ 人格
- **WHEN** 用户评论中包含「@学霸」或选择指定人格
- **THEN** 被 @ 的人格必须（MUST）回复，且回复针对用户的问题

#### Scenario: AI 总结
- **WHEN** 用户请求总结讨论
- **THEN** 系统生成一条标记为 AI 的总结，引用讨论中的真实观点

### Requirement: 知识准确性约束
内容必须（MUST）区分事实、观点与不确定内容；不得虚构事实或伪造来源，必须（MUST）有来源字段或明确标注「暂无可靠来源」。

#### Scenario: 有来源
- **WHEN** 帖子包含可核查来源
- **THEN** 详情展示来源标题与链接

#### Scenario: 无来源
- **WHEN** 生成内容无法提供可靠来源
- **THEN** 明确标注不确定性，不生成假链接或假作者

### Requirement: 流式输出
AI 回复必须（MUST）支持流式输出；流式中断时必须（MUST）保留已生成内容并提示重试。

#### Scenario: 流式回复
- **WHEN** 用户请求 AI 回复
- **THEN** 前端逐步显示文本
- **AND** 完成后写入数据库并出现在评论树

### Requirement: 调用成本与降级
系统必须（MUST）记录每次 AI 调用的模型、任务、Token、延迟与估算成本，并支持每日预算与失败降级。

#### Scenario: 调用记录
- **WHEN** 任一 AI 任务完成或失败
- **THEN** 写入生成日志，管理后台可按日汇总

#### Scenario: 超出预算
- **WHEN** 当日估算成本超过配置上限
- **THEN** 新请求降级到低成本模型或离线引擎，并提示用户

### Requirement: Prompt 集中管理
Prompt 必须（MUST）以模板文件或数据库记录集中管理，支持版本、启用状态与修改，不得散落在代码中。

#### Scenario: 修改 Prompt
- **WHEN** 管理员更新某个模板版本
- **THEN** 新请求使用新版本，旧日志仍保留原版本标识

### Requirement: 内容缓存
相同主题与相近知识点的公共内容必须（MUST）可缓存复用，但个性化与私人讨论不得跨用户复用。

#### Scenario: 公共内容复用
- **WHEN** 两个用户请求同一入门主题
- **THEN** 可复用已生成的公共帖子
- **AND** 各自的评论、掌握度与私人生成记录保持隔离
