# Proposal: 刷学（Scroll2Learn）MVP

## Why

Gen Z 想学新东西，但教科书和长课程门槛高、启动成本大；社交媒体让人上瘾，却把时间花在无目标的信息流里。刷学把「刷」的轻松感与「学」的结构化目标结合：每个用户拥有一个 AI 学习社区，以双列瀑布流消费 AI 生成的知识帖子，用评论、辩论、测验和间隔复习把「看过」变成「掌握」。

现状约束：这台机器没有 Docker / PostgreSQL，只有 Node 26、Python 3.12。因此 MVP 必须在本机真实可运行（SQLite + FastAPI + Next.js），同时保留 PostgreSQL + pgvector + RLS 的生产迁移与部署路径。

## What Changes

- 新增一个可运行的 Web 应用 `shuaxue/`：FastAPI 后端 + Next.js 前端 + 共享知识种子数据。
- 匿名账户与 JWT 会话：一键进入，无注册摩擦；用户资料可编辑。
- 首页双列瀑布流：无限滚动、骨架屏、下拉刷新、主题筛选、搜索、去重、推荐理由。
- 帖子详情：正文、学习目标、核心知识点、前置知识、来源、AI 标注、点赞/收藏、评论树。
- AI 人格系统：5 个固定人格（萌新/学霸/怀疑者/老师/实践派），用户评论后生成 2-4 条不同人格回复；支持 @ 人格、继续追问、AI 总结。
- AI Provider Adapter：OpenAI-compatible（OpenAI / DeepSeek / Qwen / Cloudflare Workers AI），流式输出、结构化 JSON、任务级模型路由、Token/成本/延迟日志、失败降级到离线引擎。
- AI Content Engine：Prompt 模板集中管理并可版本化；预生成公共知识库（种子内容）+ 按需生成个性化内容；内容缓存；生成评分与重试。
- 学习引擎：知识图谱（节点/边）、学习事件、四种证据分层（兴趣/参与/理解/掌握）、测验、掌握度更新、间隔复习、规则推荐。
- 私人数据隔离：所有个人数据带 `user_id`；应用层强制过滤；提供 PostgreSQL RLS 迁移与隔离测试。
- 完整 UI：首页、帖子详情、学习主题输入、我的、消息、AI 人格设置、管理后台；浅/深色主题；ADHD-friendly 控制（字号、节奏、断点、恢复阅读位置）。
- PWA：manifest + service worker，可安装；离线缓存页面壳。
- 质量与部署：pytest 后端测试、Next.js 构建、Docker Compose、环境变量模板、备份/监控说明。

## Capabilities

### New Capabilities
- `identity-access`: 匿名账户、JWT 会话、个人资料、管理员入口、用户数据隔离与 RLS 要求。
- `feed-experience`: 双列信息流、分页/无限滚动、筛选搜索、曝光去重、推荐理由、互动计数标注。
- `ai-content`: AI Provider 适配、Prompt 管理、内容类型、AI 身份标注、人格评论、流式与降级、调用成本日志。
- `learning-engine`: 知识图谱、学习事件、证据分层、测验判分、掌握度、间隔复习、规则推荐。
- `experience-ui`: 页面结构、设计系统、主题、ADHD-friendly 交互、PWA 与可访问性。
- `platform-ops`: 本地运行、数据库迁移、测试、Docker 部署、监控/备份与环境变量。

### Modified Capabilities
无（绿地项目，`openspec/specs/` 为空）。

## Impact

- 新增目录：`shuaxue/backend`、`shuaxue/frontend`、`shuaxue/data`、`shuaxue/openspec`、`shuaxue/deploy`。
- 新增依赖：FastAPI、SQLAlchemy、Alembic、PyJWT、pytest；Next.js、React、TypeScript、Tailwind、Framer Motion。
- 数据库：本地 SQLite（开发/验收），生产 PostgreSQL + pgvector，迁移内置 RLS 策略。
- AI：无 API Key 时使用「离线引擎」并明确标注；配置 Key 后自动切换到真实模型，无需改前端。
- 不影响现有 `games/`、`opengame/`、`game-anything/`、`lab/`、`tools/`。
