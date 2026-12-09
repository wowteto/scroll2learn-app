# Proposal: 长期 AI 角色、教材导入与主题锁定

## Why

用户不会点开每一篇帖子，也不想每次重新认识 AI。AI 博主应成为可长期 @ 的角色；用户还应能导入自己的教材学习；选择一个主题（如「计算机科学」）后，学习方向不应再被混合推荐带偏。这三件事共同把「刷」升级为连续、可积累的学习关系。

## What Changes

- **AI 博主成为长期角色**：帖子作者的 AI 人格在评论区始终可 @，默认参与讨论；按「用户 + 人格」保存长期记忆（聊过的主题、次数、最近帖子），后续回复可接上上文；UI 明确「本帖 AI 博主 / 长期角色」。
- **教材导入**：支持上传 `.txt` / `.md` / `.pdf` 或粘贴文本，存为私有教材，自动切成课时；用户可按课时阅读、标记完成；教材与进度按用户隔离。
- **主题方向锁定**：用户选择「计算机科学」后，`active_topic` 持久化，Feed 默认只推送该主题；点「全部」解除；学习目标也会锁定对应领域。探索只在同一方向内换难度/类型，不跨领域。
- **CF 对接准备**：新增本地 `connect-cloudflare.ps1`，安全提示输入 Account ID / API Token，写入后端 `.env` 并测试一次 Workers AI；不把 Key 放前端或聊天。
- 新增表：`persona_memories`、`learning_materials`、`material_lessons`；`user_preferences.active_topic`；Alembic `0004` + RLS。
- 新增 API：`GET/PUT /api/personas/{key}/memory`（读）、`POST /api/materials/import`、`GET /api/materials`、`GET /api/materials/{id}`、`POST /api/materials/{id}/lessons/{lesson_id}/complete`；Feed 返回 `active_topic`。

## Capabilities

### New Capabilities
- `persona-continuity`: AI 博主长期角色、@ 参与、跨帖子记忆与 UI 身份标注。
- `textbook-import`: 私有教材上传/粘贴、切课时、阅读进度与隔离。
- `topic-track`: 单一主题方向锁定、Feed 默认过滤、目标联动与解除。

### Modified Capabilities
无。

## Impact

- 后端：models、0004 迁移、personas/comments/posts 路由、materials 路由、Feed 过滤、学习目标、RLS。
- 前端：帖子详情 AI 博主卡与评论区、`/learn` 教材区、`/learn/materials/[id]` 阅读页、TopicChips 持久化、类型。
- 依赖：`python-multipart`、`pypdf`。
- 不新增模型调用（AI 记忆与教材切片本地完成）；真实回复仍可走 Provider。
