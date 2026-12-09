# Proposal: 长期社交级记忆

## Why

现有记忆只有「每人每人格最近 6 个主题 + 一句摘要」，AI 记得“聊过什么”，
不记得“你是谁、长期在构建什么”。要做长期可用的社交级记忆，需要事件流、语义检索、
巩固与遗忘、以及用户可见可删的权限。

## What Changes

- 新增 `memory_events`：每次互动写一条结构化事件（kind、摘要、主题、人格、来源、权重、向量）。
- 新增 `user_models`：把事件巩固成用户模型（偏好、主题、摘要）。
- 检索：本地确定性哈希向量（128 维）+ 余弦相似度 + 时间衰减 + 权重混合排序；
  向量以 JSON 存储，后续可直接换 pgvector 索引，无需改数据结构。
- 巩固与遗忘：按天数衰减权重（0.98/天），删除过旧且过轻的事件，最多保留 500 条。
- 权限：`/api/memory` 返回本人记忆；可删除单条、全部忘掉、手动整理；其他用户看不到。
- 注入：人格回复前用检索到的相关旧记忆替换/补强原摘要。
- 前端 `/memory`：展示长期印象、偏好标签、事件列表与删除/全部忘掉/整理按钮。
- 迁移 `0009_memory`。

## Capabilities

### New Capabilities
- `long-term-memory`：事件流、语义检索、巩固与遗忘、用户可见与删除。

### Modified Capabilities
- `persona-continuity`：人格记忆来源从「摘要」升级为「摘要 + 相关事件」。

## Impact

- 后端：`models.py`、`services/memory.py`、`routers/memory.py`、`services/personas.py`、`main.py`、`alembic/versions/0009_memory.py`。
- 前端：`app/memory/page.tsx`、侧边栏入口。
- 测试：`tests/test_memory.py`（11 条）。
