# Tasks: 长期角色、教材与方向锁定

## 1. 数据与迁移
- [x] 1.1 `persona_memories`、`persona_relationships`、`learning_materials`、`material_lessons` 模型 + 索引
- [x] 1.2 `user_preferences.active_topic` 字段
- [x] 1.3 Alembic `0004`（新表/列 + PostgreSQL RLS）
- [x] 1.4 SQLite 启动补列 `ensure_sqlite_columns()`
- [x] 1.5 RLS 静态测试更新

## 2. 长期 AI 角色
- [x] 2.1 记忆服务：upsert、读取、摘要、上限
- [x] 2.2 评论：作者人格强制参与，@ 作者必回
- [x] 2.3 离线/线上回复注入真实记忆
- [x] 2.4 `/personas` 返回当前用户记忆
- [x] 2.5 帖子详情作者卡「长期角色 / 和 TA 讨论」
- [x] 2.6 评论 chip 作者置顶 + 「本帖 AI 博主」
- [x] 2.7 设置页显示「聊过 N 次」
- [x] 2.8 AI 关系表/服务：两两讨论次数、关系摘要、RLS
- [x] 2.9 多 AI 回复互相接话；`POST /posts/{id}/ai-dialogue`
- [x] 2.10 设置页 AI 关系展示；评论「让 AI 互相聊」入口
- [x] 2.11 所有 AI 评论者长期可 @（非作者人格记忆）

## 3. 教材导入
- [x] 3.1 依赖 `python-multipart`、`pypdf`
- [x] 3.2 导入 API：txt/md/pdf/paste、5MB、文本回退编码
- [x] 3.3 PDF 文本层提取与扫描版报错
- [x] 3.4 章节/句子边界切片、课时标题/摘要
- [x] 3.5 每课生成私有 Feed 卡片（visibility=private, user_id, material_id, topic=书名）
- [x] 3.6 导入后自动锁定书名为 active_topic，前端回首页
- [x] 3.7 `/learn` 导入 Dialog 只含书名/文件/粘贴，不展示知识正文
- [x] 3.8 教材列表只显示书名/卡片数/进入主题，不提供阅读器
- [x] 3.9 教材隔离、私有卡片不可见、文件限制测试

## 4. 单一主题方向
- [x] 4.1 `active_topic` 保存/读取/清除 API
- [x] 4.2 Feed 默认方向 + 显式切换持久化 + 搜索内过滤
- [x] 4.3 学习目标成功解析后锁定领域
- [x] 4.4 方向内推荐关闭跨领域探索
- [x] 4.5 首页显示当前方向，点「全部」解除
- [x] 4.6 方向持久与不混领域测试

## 5. CF 对接
- [x] 5.1 `connect-cloudflare.ps1`（BOM、SecureString、写 .env、验证）
- [x] 5.2 README CF 步骤与安全说明

## 6. 验证
- [x] 6.1 pytest 全通过（新增人物记忆/教材/方向测试）
- [x] 6.2 前端 typecheck + build
- [x] 6.3 真实浏览器：作者 @、教材导入阅读、方向锁定
- [x] 6.4 390px 移动端
- [x] 6.5 OpenSpec 严格校验 + 归档
- [x] 6.6 README / progress log
