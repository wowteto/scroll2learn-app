# Design: 长期角色、教材与方向锁定

## Context

现有 5 个 AI 人格是全局的，但回复无记忆，帖子作者也不保证参与讨论；用户只能学公共种子内容；Feed 主题筛选只在单次查询生效。三块能力都涉及「用户私有状态」，必须一起处理隔离与 RLS。

## Goals / Non-Goals

**Goals：**
- 作者 AI 人格成为本帖固定角色，默认/被 @ 时回复，跨帖子记住用户。
- 用户导入自己的 txt/md/pdf 教材，按课时学习，进度私有。
- 选定主题后持久锁定方向，Feed 与目标不跨领域；可随时解除。
- 与现有「停留不算掌握」原则一致：教材阅读也不直接加 mastery。

**Non-Goals：**
- 不做多人共享教材库、版权分发或公开上传。
- 不做扫描版 OCR（只提取有文本层的 PDF）。
- 不做人格独立聊天 App；仍在帖子评论区交流。
- 不把 CF Token 写进前端或数据库。

## Decisions

### D1. 人格记忆按 (user_id, persona_id) 聚合
```
persona_memories
  id, user_id, persona_id
  topics JSON          # 最近主题，最多 6
  recent_points JSON   # 最近知识点名称，最多 6
  last_post_id
  interaction_count
  summary              # 可读中文摘要
  created_at/updated_at
  UNIQUE(user_id, persona_id)
```
- 每次 AI 回复后 upsert：次数 +1，合并主题/知识点，摘要用真实字段。
- 回复时读取该用户对每个人格的记忆；无记忆时不提「上次」。
- 离线引擎在 `teacher`/`expert` 回复前可加一句「上次我们聊到『X』，这次接上」，但最多一句，避免重复。
- 线上 Prompt 增加 `persona_memory` 变量，只注入与当前用户/人格相关的真实摘要。
- `GET /api/personas` 返回当前用户的 `memory` 摘要；帖子详情作者卡显示「长期角色」。
- 备选：按会话记忆。放弃原因：用户要的是长期角色，且跨帖子才体现连续性。

### D2. 作者人格参与规则
- `choose_personas` 增加 `author_persona`：作者始终排第一；若用户 @ 了别人，仍保留作者 + 被 @ 者 + 1–2 个偏好人格，总数 2–4。
- 作者被用户设置停用时，仍可被 @；默认自动回复保留作者，因为它是本帖博主（UI 标注）。
- 普通人格停用只影响自动选择。
- 作者人格的回复会更新该用户对作者的人格记忆。

### D2b. AI 之间的关系（同一用户社区内）
```
persona_relationships
  id, user_id
  persona_a_id, persona_b_id   # 固定按 id 排序去重
  interactions                  # 共同讨论次数
  affinity                      # 真实互动累计，不做排名
  last_topic
  summary                       # 「刚认识/常聊/默契」+ 真实次数
  UNIQUE(user_id, persona_a_id, persona_b_id)
```
- 每次一轮多 AI 回复后，对每对人格 +1 interactions，更新最近主题与摘要。
- 关系标签：≤2「刚认识」，≤5「常聊」，>5「默契搭档」；不显示好友数/排名。
- Prompt 注入 `persona_relationships`，要求「可以回应另一位人格的具体观点，不要机械互夸」。
- 离线回复在 2 条以上时，让后一条自然接一句「先回应一下 {other.name}」；只接一次，避免机器人感。
- `POST /posts/{id}/ai-dialogue`：选作者 + 一个不同人格，生成一轮 2 条 AI 互聊，持久化成评论树（根 + 回复），更新记忆与关系。离线时用模板，线上走同一 Prompt。
- 设置页展示关系与真实次数；所有关系仅当前用户可见。

### D3. 教材导入与切片
```
learning_materials
  id, user_id, title, source_type(txt/md/pdf/paste), original_filename
  char_count, lesson_count, status, created_at/updated_at
material_lessons
  id, material_id, user_id, position, title, content, summary
  completed_at, created_at/updated_at
```
- 上传：`UploadFile`（≤5 MB）+ 可选粘贴 `text`；`python-multipart`。
- 文本：UTF-8，失败回退 GB18030；NUL 清理。
- PDF：`pypdf.PdfReader` 逐页提取；无文本 → 400「扫描版无法提取」。
- 切片：
  1. 先按 `# 标题` / `第 X 章/节` / `Chapter N` 切；
  2. 每段 > 1800 字符再按句子（`。！？.!?\n`）切成 ≤1800；
  3. 最多 60 课，超出合并相邻段；
  4. 标题取真实标题或首句 24 字，摘要取前 140 字。
- 保存只有提取文本，不存原文件；教材/课时均带 `user_id` 以支持 RLS。
- 每个课时同时生成一张私有 Feed 卡片（`posts.visibility=private`、`user_id`、`material_id`、`topic=书名[:64]`）：
  - 作者用「知了老师」但标注 `ai_generated=false` / `provider=user-material` / 「教材整理」；
  - 标题=章节标题，正文=原文，key point=首句，封面 label 为「教材卡片」；
  - 不生成公开知识节点，不写入公共库。
- 导入成功后把 `active_topic` 设为书名，前端回首页；不跳阅读器。
- 完成课时接口保留给未来，但 UI 不展示阅读器；学习靠刷卡片和现有脉冲。
- 备选：把教材生成公开帖子。放弃原因：私人与版权风险；MVP 只生成用户私有卡片。

### D4. 当前方向
- `user_preferences.active_topic`（可空）。
- Feed 解析顺序：显式 `topic` > `active_topic` > 全部。
- 显式 `topic` 与当前不同 → 更新 `active_topic`（用户点击 chip 即持久化）。
- 「全部」→ 前端 `PUT /auth/preferences {active_topic: null}`。
- 学习目标解析成功 → 设置 `active_topic=domain`，计划节点只取该 domain。
- 锁定方向时：
  - 候选严格 `Post.topic == active_topic`；
  - 关闭跨主题探索；同主题内仍可按难度/类型探索；
  - 每主题上限恢复 4，避免只有 2 篇。
- 搜索在锁定方向内执行；清空方向才搜全库。
- 备选：只靠前端 query 参数。放弃原因：刷新/重开就丢失，不符合「设定方向」。

### D5. SQLite 兼容
- 生产：Alembic `0004`（角色/教材/方向）+ `0005`（`posts.visibility/user_id/material_id` + RLS）。
- 本地已有 SQLite：`create_all` 不会加列，启动时执行 `ensure_sqlite_columns()`：
  - `user_preferences.active_topic`、`posts.visibility/user_id/material_id` 缺失则补列；
  - 新表由 `create_all` 自动创建。
- 这样不丢现有浏览数据与脉冲。

### D6. API
- `GET /api/personas` 增加每人 `memory`。
- 评论创建：作者人格强制参与；回复后 upsert 记忆。
- `POST /api/materials/import`（multipart 或 JSON text）
- `GET /api/materials`
- `GET /api/materials/{id}`
- `POST /api/materials/{id}/lessons/{lesson_id}/complete`（toggle 完成/取消）
- `DELETE /api/materials/{id}`（可选）
- Feed 返回 `active_topic`；`PUT /api/auth/preferences` 支持 `active_topic`。

### D7. UI
- 帖子详情：作者卡增加「AI 博主 · 长期角色」与「和 TA 讨论」按钮（跳到评论区）；评论 chip 作者置顶，标「本帖 AI 博主」。
- 设置页：每个人格显示「和 TA 聊过 N 次 · 最近 X」。
- 学习页：新增「我的书」区；导入 Dialog 只含书名、文件/粘贴与「导入并生成主题」；导入后直接回 Feed，主题被锁定。
- 不提供教材阅读器页面；教材正文只以卡片形式出现在信息流里。
- 首页 TopicChips：当前方向持久化；显示「当前方向：X」与解除入口。
- 所有教材阅读明确「阅读不直接加掌握度」。

### D8. CF 对接
- 新增 `scripts/connect-cloudflare.ps1`（UTF-8 BOM）：
  - 提示输入 Account ID 和 API Token（Token 用 SecureString，不写日志）；
  - 更新 `backend/.env` 的 `AI_PROVIDER/CF_ACCOUNT_ID/CF_API_TOKEN/CF_MODEL`；
  - 用一次极小 `chat/completions` 验证，失败给可读提示；
  - 提示重启后端。
- 不自动登录 Cloudflare；账号授权必须用户本人完成。
- 管理后台仍只显示 provider 与成本，不显示 Token。

## Risks / Trade-offs

- [记忆污染/过度引用] → 只存真实主题/知识点/摘要，最多 6 条；引用最多一句。
- [作者人格喧宾夺主] → 作者 + 2–3 个其他人格，仍保持差异；不重复。
- [PDF 解析失败] → 明确 400，不伪造内容；扫描版暂不支持。
- [教材版权] → 只私有、不公开、不提供下载分发；用户自担上传内容的权利。
- [方向锁死] → 「全部」随时解除；目标未覆盖不锁定。
- [SQLite 旧库缺列] → 启动补列；生产迁移。
- [RLS 未本机实测] → 0004 策略 + 测试，生产清单验证。

## Migration Plan

1. 生产 `alembic upgrade head` → `0004_persona_materials_track`。
2. 本地启动自动补 `active_topic` 列；`create_all` 建新表。
3. 旧用户 `active_topic` 为空 → 行为不变（多主题）。
4. 回滚：drop 新表/列/策略；前端在字段缺失时降级。
