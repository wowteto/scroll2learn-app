# long-term-memory Specification

## Purpose

让 AI 人格拥有长期、可按语义检索、可巩固与衰减、并且用户能够查看和删除的社交级记忆；这样人格能像熟人一样记得用户长期在学什么、偏好什么，而不是只保留最近几条摘要。

## Requirements

### Requirement: 结构化记忆事件
系统必须（MUST）把每次值得记住的互动写成结构化事件，而不是只保留静态摘要。

#### Scenario: 人格回复
- **WHEN** AI 人格对用户评论生成回复
- **THEN** 每个回复写入一条事件，包含人格、帖子、主题、摘要与来源（真实模型/离线）

#### Scenario: 事件字段
- **WHEN** 事件被写入
- **THEN** 至少包含 kind、summary、weight、embedding、source、created_at
- **AND** 事件按 user_id 隔离

### Requirement: 语义检索
系统必须（MUST）在生成回复前按相关度检索旧记忆，而不是只取最近几条。

#### Scenario: 相关旧事
- **WHEN** 用户评论与历史记忆语义相近
- **THEN** 命中的旧记忆被注入提示词
- **AND** 检索可按人格过滤

#### Scenario: 无记忆
- **WHEN** 用户还没有任何事件
- **THEN** 检索返回空，回复继续生成，不报错

### Requirement: 巩固与遗忘
系统必须（MUST）定期把事件巩固为用户模型，并让旧记忆权重随时间衰减。

#### Scenario: 巩固
- **WHEN** 新事件写入或用户手动整理
- **THEN** 更新用户模型摘要与偏好标签

#### Scenario: 遗忘
- **WHEN** 事件过旧且权重过低
- **THEN** 该事件被删除
- **AND** 事件总数上限为 500

### Requirement: 用户可见与删除
系统必须（MUST）让用户看到 AI 记住了什么，并能删除单条或全部忘记。

#### Scenario: 查看
- **WHEN** 用户打开 `/api/memory`
- **THEN** 返回本人用户模型与事件列表
- **AND** 其他用户看不到这些事件

#### Scenario: 删除
- **WHEN** 用户删除一条记忆
- **THEN** 该事件从检索与用户模型中移除

#### Scenario: 全部忘掉
- **WHEN** 用户请求忘记全部
- **THEN** 本人事件与用户模型摘要被清空
- **AND** 旧版人格摘要同步清空

### Requirement: 向量存储可替换
向量必须（MUST）以可迁移形式存储，使 SQLite 与 PostgreSQL 都能用。

#### Scenario: 本地运行
- **WHEN** 使用 SQLite
- **THEN** 检索在应用层用余弦相似度完成
- **AND** 不需要 pgvector

#### Scenario: 升级 Postgres
- **WHEN** 后续接入 pgvector
- **THEN** 事件表结构不需要重写
