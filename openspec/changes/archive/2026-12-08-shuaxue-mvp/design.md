# Design: 刷学 MVP 技术设计

## Context

- 目标机器：Windows，已有 Node 26（`C:\Program Files\nodejs`）与 Python 3.12（`%LOCALAPPDATA%\Programs\Python\Python312`），二者均未在 PATH 中。
- 没有 Docker、PostgreSQL、Git、全局 OpenSpec（已用 npm 用户目录安装 OpenSpec 2.3.0）。
- 因此本地验收使用 **SQLite + FastAPI + Next.js**；生产路径保留 **PostgreSQL + pgvector + RLS + Docker Compose**。
- 现有 `games/`、`opengame/`、`game-anything/` 等项目不得修改；本变更全部落在 `shuaxue/`。

需求见 `proposal.md` 与 `specs/*/spec.md`。

## Goals / Non-Goals

**Goals:**

- 交付一个本机可启动、可匿名登录、可刷、可评论、可测验、可复习的完整闭环。
- 所有 AI 内容与互动都有明确 AI 标注；无密钥时有诚实的离线引擎。
- 数据模型一次设计到位，SQLite 可跑、PostgreSQL 可迁移、RLS 有策略。
- UI 达到消费级产品完成度：双列瀑布流、动效、深浅色、PWA、ADHD 控制。

**Non-Goals:**

- 不做原生 App、不做实时多人协作、不做复杂推荐模型训练。
- 不接入支付、短信、邮箱验证。
- 不承诺所有学科内容质量；MVP 聚焦 6 个领域的高质量种子内容。
- 不在本地运行 PostgreSQL 容器。

## Decisions

### D1. 单仓库双服务：`backend/` + `frontend/`

- FastAPI 负责认证、数据、AI、推荐与学习逻辑；Next.js 只做 UI 与 API 代理。
- 备选：Next.js API Routes 一体化。放弃原因：Python AI/学习生态更合适，且规格要求 FastAPI。
- 前端通过 Next `rewrites` 把 `/api/*` 代理到 `http://127.0.0.1:8000`，避免 CORS 与密钥暴露。

### D2. 数据库：SQLAlchemy 统一模型 + SQLite 本地 / PostgreSQL 生产

- 所有 UUID 以字符串存储（SQLite 兼容），时间用 UTC。
- `DATABASE_URL` 决定方言；SQLite 自动 `create_all`，PostgreSQL 走 Alembic。
- JSON 字段使用 SQLAlchemy `JSON`，pgvector 列只在 PostgreSQL 迁移中创建。
- 备选：仅 SQLite。放弃原因：无法满足 RLS/向量生产要求。
- 备选：本地强装 PostgreSQL。放弃原因：需要管理员权限，违背本机约束。

### D3. 认证：匿名账户 + JWT

- `POST /api/auth/anonymous` 创建用户、资料与偏好，返回 `access_token`。
- JWT HS256，`sub=user_id`，有效期 30 天；前端存 `localStorage`。
- 管理员用 `X-Admin-Token`（环境变量）或 `role=admin`，不暴露到前端包。
- 备选：Cookie Session。放弃原因：PWA + 本地跨端口调试更简单用 Bearer；生产可加 HttpOnly Cookie。

### D4. 数据隔离：应用层强制 + PostgreSQL RLS

- 所有私人查询必须带 `user_id == current_user.id`，由依赖注入统一提供，禁止路由里手写“取所有”。
- 私人表（comments 的用户行、user_mastery、learning_events、feed_impressions、user_preferences、notifications、ai_generation_logs）启用 RLS：
  `USING (user_id = current_setting('app.user_id', true)::uuid)`。
- 每个请求在 Postgres 上执行 `SET LOCAL app.user_id = ...`；SQLite 无 RLS，用测试覆盖应用层隔离。
- 公共表（posts、post_sources、knowledge_nodes/edges、ai_personas、prompt_templates）允许读，写仅管理员。
- 备选：只靠应用层。放弃原因：规格明确要求 RLS。

### D5. 数据模型

核心表（UUID 主键、`created_at`、`updated_at`、`status`）：

| 表 | 关键字段 |
|---|---|
| users | id, handle, role, is_anonymous, created_at |
| user_profiles | user_id, display_name, avatar_seed, goal, level, ai_tone, text_scale, pace_mode, onboarded |
| user_preferences | user_id, topics[], persona_settings(JSON), notifications(JSON), theme |
| ai_personas | id, key, name, emoji, style, system_prompt, enabled |
| posts | id, author_persona_id, type, title, body, summary, cover(JSON), topic, difficulty, learn_goal, core_points(JSON), prerequisites(JSON), discussion_question, ai_generated, provider, model, quality_score, like_count_ai, comment_count_ai, status, published_at |
| post_sources | id, post_id, title, url, publisher, credibility, note |
| comments | id, post_id, user_id(NULL for AI), parent_id, root_id, depth, body, is_ai, persona_id, provider, model, status |
| post_reactions | id, post_id, user_id, kind(like/collect), created_at, UNIQUE(user_id,post_id,kind) |
| knowledge_nodes | id, slug, name, domain, summary, difficulty, quiz(JSON), status |
| knowledge_edges | id, from_node_id, to_node_id, relation(prerequisite/related/contains) |
| post_knowledge | post_id, node_id, weight |
| user_mastery | user_id, node_id, score(0-100), evidence_level, attempts, correct, last_studied_at, next_review_at, UNIQUE(user_id,node_id) |
| learning_events | id, user_id, post_id, node_id, type, payload(JSON), created_at |
| feed_impressions | id, user_id, post_id, position, reason, created_at |
| ai_generation_logs | id, user_id, task, provider, model, prompt_template_id, prompt_version, tokens_in, tokens_out, latency_ms, cost_usd, success, error, created_at |
| prompt_templates | id, key, version, title, body, variables(JSON), model_task, enabled |
| notifications | id, user_id, type, title, body, link, read_at, created_at |
| quiz_attempts | id, user_id, node_id, post_id, answers(JSON), score, passed, created_at（辅助审计） |

索引：`posts(topic,status)`、`posts(published_at)`、`comments(post_id,root_id)`、`feed_impressions(user_id,created_at)`、`user_mastery(user_id,next_review_at)`、`learning_events(user_id,created_at)`。

- 备选：评论闭包表。放弃原因：MVP 用 `parent_id+root_id+depth` 足够，树深 ≤ 4。

### D6. Feed 与推荐

- `GET /api/feed?cursor=&limit=&topic=&q=`。
- 候选 = 公开已发布帖子；过滤已曝光（`feed_impressions` 最近 N 条）。
- 评分（规则）：
  `0.30 兴趣匹配 + 0.25 目标匹配 + 0.15 前置缺口 + 0.15 复习到期 + 0.10 质量 + 0.05 新鲜度 - 重复惩罚`。
- 多样性：同 topic 连续出现时降权；每条结果附 `reason`，由真实信号模板生成。
- 游标：`base64(score_bucket + post_id)`，便于扩展；MVP 也可用 offset，但统一走游标接口。
- 备选：向量召回。放弃原因：无 embedding 依赖，规则推荐已可解释；接口预留。

### D7. 学习引擎

- 事件类型：`view / like / collect / comment / question / quiz / explain / review / skip`。
- 证据分层：`interest`（view/like）、`participation`（collect/comment）、`understanding`（quiz 答对/解释被评估）、`mastery`（多次通过 + 延迟复习通过）。
- 掌握度：测验答对 +8（上限 100），答错 -2 且 `next_review_at` 提前；复习通过 +5；解释由离线规则/模型评估。
- 间隔：Leitner 简化，`interval = [1,3,7,14,30,60]` 天，按连续通过次数取档。
- 目标是“鼓励而非惩罚”：断签不清零、不扣分、只提示继续。

### D8. AI Provider Adapter

```
AIClient.chat(task, messages, json_schema=None, stream=False) -> AIResult
```

- `OpenAICompatibleProvider`：`POST {base_url}/chat/completions`，支持 `response_format={"type":"json_object"}`、SSE。
- 预设：`openai` / `deepseek` / `qwen` / `cloudflare`（Cloudflare Workers AI OpenAI-compatible）。
- `OfflineProvider`：无密钥时用种子内容与规则模板生成，结果 `provider="offline-engine"`，前端标注“离线引擎”。
- 任务路由 `AI_TASK_MODELS`（JSON）：`title`、`post`、`explain`、`debate`、`eval` 各配 model/max_tokens/temperature。
- 失败：超时/429/5xx → 1 次重试 → 降级到离线引擎；所有尝试写 `ai_generation_logs`。
- 成本：按可配置单价估算，`/api/admin/stats?days=1` 汇总。

- 备选：LangChain。放弃原因：依赖重、抽象不透明；手写薄适配层更可控。

### D9. Prompt 管理

- `backend/prompts/*.md`，YAML front matter：`key, version, task, variables`。
- 启动时加载并 upsert 到 `prompt_templates`；DB 可作为覆盖层（管理员改版本后优先）。
- 日志记录 `prompt_template_id + version`，便于回溯。
- 备选：全部存 DB。放弃原因：文件可 review、可版本化，且无 Git 也能改。

### D10. AI 人格

- 5 个固定人格：`beginner / expert / skeptic / teacher / practitioner`。
- 生成 2-4 条：按用户偏好启用集合 + 帖子难度/类型选择；`@` 指定时必选该人格。
- 离线引擎使用模板 + 帖子真实字段（核心知识点、讨论问题、来源）组装，不是随机假话；输出仍标注 AI。
- 去重：对生成结果做 trigram/关键词相似度过滤；不足 2 条时补一个不同角度。
- 安全：系统 Prompt 明确“不得编造事实/来源；不确定要标注；不传播错误信息制造冲突”。

### D11. 前端架构

- Next.js App Router + TypeScript strict + Tailwind + 自建 shadcn 风格 primitives（Radix Dialog/Tabs/Switch + CVA）。
- Framer Motion：卡片入场、详情转场、评论出现；尊重 `prefers-reduced-motion`。
- 数据：轻量 `SWR` 或自写 `useApi`；MVP 用自写 hooks + AbortController，避免额外依赖。
- 状态：`AppProvider` 管 token、用户、主题、字号、节奏；localStorage 持久化。
- 双列：CSS multi-column（`columns-2` + `break-inside-avoid`），桌面最大宽度 880px，保持阅读舒适。
- 封面：根据 post.cover（emoji + 渐变色）渲染 CSS/SVG 封面，无外链图片，加载稳定。
- PWA：`manifest.webmanifest` + `public/sw.js` 缓存壳与 GET 页面；安装提示。
- 备选：虚拟列表。放弃原因：双列瀑布流 + 20-50 条/批，DOM 量可控。

### D12. UI 设计系统

- 品牌：刷学 / Scroll2Learn；Logo 为“翻动的卡片 + 火花”几何标记，原创 SVG。
- 色彩（语义 token）：
  - light：bg `#F7F6F2`、surface `#FFFFFF`、ink `#14151A`、muted `#6B6F76`、primary `#4F46E5`(iris)、accent `#FF7A45`(tangerine)、success `#0F9D74`。
  - dark：bg `#0C0D12`、surface `#15171F`、ink `#F4F4F5`、muted `#9CA0AA`、primary `#8B85FF`、accent `#FF9A6B`。
- 字体：`ui-sans-serif, "PingFang SC", "Microsoft YaHei", system-ui`；标题 700、正文 400/500；行高 1.6-1.75。
- 圆角：卡片 20px、按钮 999px、小标签 8px；阴影仅两级，深色用边框替代重阴影。
- 间距：4pt 基础；页面 16px，卡片 12px，桌面 24px。
- 动效：120/200/320ms，cubic-bezier(.2,.8,.2,1)；不使用弹跳式干扰动画。
- ADHD：字号三档（15/17/19）、慢刷模式（每 6 条暂停）、详情“继续上次位置”、短/长内容切换。
- 状态：Skeleton（卡片骨架）、Empty（插画式几何 + 文案）、Error（可重试）、Offline。

### D13. 测试

- `pytest` + FastAPI TestClient + 临时 SQLite：认证、401、跨用户隔离、feed 去重、评论树、测验掌握度、@人格、离线降级、健康检查。
- 前端：`npm run build` 必须通过；`npm run typecheck`；关键页面手工浏览器验收。
- RLS：提供 `tests/test_rls_sql.py` 检查策略 SQL 存在；真实 RLS 需 PostgreSQL，文档标注未在本机执行。

### D14. 部署

- `deploy/docker-compose.yml`：`db`（pgvector/pgvector:pg16）、`backend`、`frontend`。
- 后端启动脚本：等待 DB → `alembic upgrade head` → uvicorn。
- 前端多阶段构建，`NEXT_PUBLIC_API_BASE` 指向 `/api`（反向代理）。
- 环境变量模板 `.env.example`；生产用 Cloudflare Tunnel/Cloudflare Pages + 后端容器或 Railway/Fly。
- 日志：structlog 风格 JSON（stdlib logging + JSON formatter），请求 ID 中间件。
- 备份：`pg_dump` 每日 + 恢复演练说明。

## Risks / Trade-offs

- [SQLite 与 PostgreSQL 行为差异] → 模型层避免方言特性；迁移 CI 预留 Postgres job；关键 SQL 用 SQLAlchemy 表达式。
- [本机无 Docker，RLS 未真跑] → 提供策略 SQL 与单测；README 明确“本机未验证 RLS”，生产部署清单要求真实验证。
- [无模型密钥时内容同质] → 离线引擎只用种子知识 + 结构化模板；UI 明确离线模式；接 CF AI 后自动升级。
- [Next 26/Node 26 兼容性] → 选用稳定 Next 版本，先跑 `npm run build`；必要时降级依赖。
- [双列瀑布流顺序] → CSS columns 阅读顺序为列优先；对 feed 可接受，详情与评论不受影响。
- [AI 内容准确性] → 种子内容人工编写并带来源；生成内容强制来源/不确定标注；禁止用错误制造互动。
- [成本失控] → 每日预算、任务级模型、缓存与离线降级；管理后台可见成本。

## Migration Plan

1. 本地：建 venv → 安装后端依赖 → 首次启动自动建表并 seed → 启动前端。
2. 生产：`docker compose up`，后端自动 `alembic upgrade head`；RLS 迁移在 Postgres 方言执行。
3. 回滚：迁移按版本 downgrade；数据备份先于升级；前端可独立回滚镜像。
4. 从 SQLite 迁 Postgres：导出 seed 与用户数据脚本（MVP 不强制迁移用户；生产从空库开始）。

## Open Questions

- Cloudflare Workers AI 的最终模型名与账号 ID 由用户接入时提供；适配器已预留。
- 生产域名与托管组合（Cloudflare Pages + Tunnel / Railway）待用户决定，不影响本地 MVP。
