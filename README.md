# 刷学 Scroll2Learn

> 像刷社交媒体一样，学会任何知识。
> Local-first · Bring your own AI key · Apache-2.0

一个真实可运行的全栈产品：手机优先的双列知识瀑布流、AI 人格讨论、知识图谱、测验、掌握度与间隔复习。AI 内容始终标注 AI 身份；冷启动不依赖真人创作者。

**方向（2026-12 起）：本地开源 + 自带 Key（BYO）。** 项目不内置任何第三方 API Key；
用户在自己的电脑上运行，导入自己的模型 Key 才能生成 AI 内容；没有 Key 时用离线引擎，
界面明确显示「离线模式」。

---

## 1. 现在能玩到什么

| 闭环步骤 | 状态 | 说明 |
|---|---|---|
| 匿名账户一键进入 | ✅ | 也可注册邮箱账户；登录页可「先匿名体验」 |
| 注册/登录与法律闭环 | ✅ | 邮箱注册/登录、匿名升级保留进度、删除账户、隐私/服务/退款页、条款接受记录 |
| 邮箱验证与找回密码 | ✅ | 6 位验证码（哈希/15 分钟/用途隔离）、`/forgot-password`、开发模式验证码、生产无 SMTP 直接 503 |
| 双列瀑布流 | ✅ | 无限滚动、骨架屏、下拉刷新、主题筛选、搜索、去重 |
| 帖子详情 | ✅ | 正文、学习目标、重点、前置、来源、AI 标注、点赞/收藏 |
| AI 人格评论 | ✅ | 5 个人格，2–4 条不同视角，@ 指定人格，多层回复树 |
| 长期 AI 角色 | ✅ | 所有评论人格可长期 @、跨帖子记忆；作者强制参与；AI 之间有讨论关系与互聊 |
| 教材导入 | ✅ | txt/md/pdf/粘贴 → 自动切课时；一次一课；进度私有；阅读不算掌握 |
| 单一学习方向 | ✅ | `active_topic` 持久化；Feed 与目标只推一个领域；点「全部」解除 |
| 用户评论 → AI 回复 | ✅ | 同步生成；真实模型或离线引擎；通知 |
| AI 总结讨论 | ✅ | 共识 / 分歧 / 未解决 |
| 学习目标 | ✅ | 「我想学习计算机科学」→ 领域 + 4 个入门节点 + 帖子 |
| 知识测验 | ✅ | 判分、解析、掌握度 +8、复习日期 |
| 主动解释 | ✅ | 用自己的话说，离线/模型评估，理解证据 |
| 间隔复习 | ✅ | 待复习列表、复习动作、间隔 1/3/7/14/30/60 天 |
| Feed 根据学习调整 | ✅ | 目标、掌握度、前置缺口、复习到期、质量、多样性 |
| 刷动自适应推送 | ✅ | 逐卡可见性/停留/快速划走/点开 → 学习脉冲 → 难度/主题/探索 |
| 来源核验与联网检索 | ✅ | 链接健康核验、维基/商业搜索适配、来源 badge、用户报错；链接可访问 ≠ 事实正确 |
| 可插拔 Provider | ✅ | OpenAI 兼容 / Anthropic / Ollama / 离线；多 Provider 管理、连接测试、切换模型、Key 只在服务端 |
| 人格包 / 知识包 | ✅ | `/packs` 导出/导入纯 JSON 包、幂等、3 个官方包一键导入；格式见 `docs/PACK-FORMAT.md` |
| 我的 / 消息 / 人格设置 / 管理后台 | ✅ | 含浅深色、字号、慢刷模式 |
| PWA | ✅ | manifest + service worker + 离线壳 |
| 真实浏览器验收 | ✅ | 匿名→刷→详情→评论→AI 回复→测验→我的→目标→管理；账户、Provider、包导入也各有闭环 |

未完成/限制见第 9 节，不伪装成已完成。

---

## 2. 最快启动（Windows）

1. 双击 `start.cmd`（会启动后端 8000 + 前端 3000）
2. 打开 `http://127.0.0.1:3000`
3. 结束：双击 `stop.cmd`

### 手动启动（如果脚本被安全策略拦住）

```powershell
# 后端
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# 前端（另一个窗口）
cd frontend
npm run dev
```

### 怎么玩

- 打开首页 → 上下滚动 → 点卡片看正文 → 评论 / @ 人格 → 点赞
- 学习页：测验 → 解释 → 复习
- 「我的」可切主题、字号、慢刷模式

### 登录方式（三种，任选）

| 模式 | 需要邮箱/SMTP | 数据在哪 | 适合谁 |
|---|---|---|---|
| 匿名体验 | 不需要 | 本机 | 只想先玩 30 秒 |
| **本机账户**（用户名 + 密码） | **不需要** | 本机 | 自己电脑长期用，不想配邮箱 |
| 邮箱账户 | 需要（自己接 SMTP 或开发模式） | 本机 / 部署机 | 多设备、要验证码/找回密码 |

- **本机账户只允许在这台电脑上创建**（回环地址），用户名 3–20 位小写字母/数字/`_`，密码至少 8 位。
  它不经过任何邮件服务，也不发验证码。
- 邮箱账户：注册/绑定后发 6 位验证码（15 分钟）；未验证时全局横幅可重发/确认；`/forgot-password` 找回。
- 开发模式未配置 SMTP 时，验证码直接显示在页面上（仅限 `environment != production`）。
- 生产环境未配置 SMTP 时，注册/验证请求返回 503，**不会假装已发送**。
- 匿名用户可在「我的」→「绑定邮箱保存进度」，升级后 `user_id` 不变，评论/记忆/教材/掌握度都保留。

### 自己接邮箱（SMTP）

任何支持 SMTP 的邮箱都能用（QQ 邮箱、163、Gmail、Resend、Mailgun…）：

```env
SMTP_HOST=smtp.example.com
SMTP_PORT=587
SMTP_USER=no-reply@example.com
SMTP_PASSWORD=你的SMTP密码或应用专用密码
SMTP_FROM=刷学 <no-reply@example.com>
SMTP_TLS=true
```

- 改完重启后端即可；不需要改代码。
- 没有 SMTP 又想要账户：用「本机账户」，完全不需要邮箱。
- 注意：部署到公网时，本机账户会被拒绝（只允许回环地址），远程用户必须用邮箱。

---

## 3. 技术架构

```text
frontend/  Next.js 16（App Router）+ TypeScript + Tailwind + Radix
backend/   FastAPI + SQLAlchemy 2 + Alembic
           app/providers/   OpenAI 兼容 / Anthropic / Ollama / 离线（可插拔）
           app/services/    学习、推荐、脉冲、人格、检索、来源核验、包
data/      SQLite（本地默认） / PostgreSQL + pgvector（生产路径）
deploy/    docker-compose（Postgres + backend + frontend）
openspec/  规格与变更归档
docs/      安全检查、包格式
```

关键表（25 张）：用户/档案/偏好、人格/记忆/关系、帖子/来源/评论/反应、知识节点/关系/掌握度/学习事件、
刷动信号/曝光/脉冲、教材/课时、生成日志、Prompt 模板、通知、测验记录、内容报告。

---

## 4. 接入真实 AI（可插拔 Provider，自带 Key）

> 仓库默认没有任何 Key（`backend/.env` 全空、`AI_PROVIDER=offline`）。
> 使用者在 `/setup` 里导入自己的 Provider，项目本身不带凭据。

### Provider 架构

| 类型 | 说明 | 默认端点 | Key |
|---|---|---|---|
| `openai` | 任何 OpenAI 兼容服务（OpenAI / Groq / DeepSeek / 通义 / OpenRouter / 自建网关） | `https://api.openai.com/v1` | 需要 |
| `anthropic` | Anthropic Messages API（`/v1/messages`，`x-api-key` + `anthropic-version`） | `https://api.anthropic.com` | 需要 |
| `ollama` | 本地 Ollama（`/api/chat`，`/api/tags` 列模型） | `http://127.0.0.1:11434` | 可选 |
| `offline` | 不联网的规则引擎 | — | — |

每个 Provider 可单独设置 **Base URL、API Key、模型、超时（5–180 秒）**；
可以同时保存多个，切换「当前 Provider」和「当前模型」都立即生效，不用重启。

### 网页里管理（推荐）

1. 打开 `http://127.0.0.1:3000/setup`（无需登录；登录页底部也有入口）
2. 「添加 Provider」→ 选类型 → 填 Key / 模型（Ollama 不用 Key）
3. 点「测试」：只发一次最小请求；失败显示 `auth / rate_limit / timeout / network / model_not_found`
4. 点「设为当前」启用；在「当前模型」输入框切换模型；「取模型列表」可拉取上游模型
5. 删除最后一个 Provider 自动回到离线模式

**Key 只存本机** `backend/local_config.json`（已 gitignore），页面只显示末尾 4 位；
接口响应、422 校验错误、上游错误信息都不会回显 Key（统一替换为 `[REDACTED]`）。

### 安全与合规边界

- 只接受 API Base URL + API Key；**不导入浏览器 Cookie/登录态**，不绕过供应商订阅限制。
- Base URL 校验：只允许 `http/https`，拒绝带用户名密码、云元数据（`169.254.*`）等地址。
- 管理接口默认只允许回环地址；非本机必须带**真实** `X-Admin-Token`（占位默认值一律 403）。
- 请求超时按 Provider 设置；失败归类后降级到离线内容，不会把整站打成 500。

### 也可以直接写 env（开发者路径）

所有 Key 只放后端 `backend/.env`，不会进前端包。优先级：**本机 `/setup` 配置 > `.env` > 离线**。

```env
# OpenAI 兼容
AI_PROVIDER=groq
AI_BASE_URL=https://api.groq.com/openai/v1
AI_API_KEY=...
AI_MODEL=openai/gpt-oss-20b

# Anthropic
AI_PROVIDER=anthropic
AI_API_KEY=...
AI_MODEL=你的模型名

# Ollama（本机）
AI_PROVIDER=ollama
AI_BASE_URL=http://127.0.0.1:11434
AI_MODEL=llama3.2
```

### 命令行助手（备用）

- `configure-ai.cmd`：交互式写 `.env`（Groq / Cloudflare / Vercel / 通用 / 离线）
- `switch-ai.cmd`：一键切换已保存的 env 配置
- 注意：这两个脚本写 `.env`，不是 `/setup` 的本机配置；两边都配时以 `/setup` 为准

### 人格包 / 知识包（生态方向）

```text
GET  /api/packs                   格式信息 + 库存统计
GET  /api/packs/catalog           官方起步包目录
GET  /api/packs/catalog/{id}      取官方包（供一键导入）
GET  /api/packs/export?kind=persona|topic
POST /api/packs/import?overwrite=false
```

- 网页入口：`/packs`（导出下载 / 官方包一键导入 / 选 .json / 粘贴导入 / 覆盖开关 / 统计）
- 官方包（随仓库分发，内容许可 CC-BY-4.0）：
  - `socratic-coach` 苏格拉底教练组（2 人格）
  - `probability-101` 概率入门（3 节点 + 2 卡）
  - `computer-basics` CPU 与内存（2 节点 + 2 卡）
- 纯 JSON，无 Key、无用户数据；私教材卡片永不导出
- 幂等：人格按 `key`、节点按 `slug`、卡片按「标题+领域」
- 导入的卡片记为 `pack:<包名>`，来源标记 `unverified`
- 完整规范：`docs/PACK-FORMAT.md`

### 许可证

- 代码：**Apache License 2.0**（根目录 `LICENSE`）
- 包内容：默认 **CC-BY-4.0**（写在包的 `license` 字段里）
- 许可证不等于「内容正确」：官方包来源仍标 `unverified`，链接可访问 ≠ 事实正确

### 任务级模型 / 成本

```env
AI_TASK_MODELS={"post":"gpt-4o-mini","debate":"gpt-4.1-mini","eval":"gpt-4o-mini","explain":"gpt-4.1-mini"}
AI_PRICES={"gpt-4o-mini":{"in":0.15,"out":0.60},"gpt-4.1-mini":{"in":0.40,"out":1.00}}
AI_DAILY_BUDGET_USD=2.0
AI_MAX_RETRIES=1
AI_REASONING_EFFORT=low
```

- 支持流式 SSE：`POST /api/ai/stream-comment`
- 结构化 JSON：`response_format`，不支持时自动去掉重试
- `@cf/...` 模型成本按 0 计算（Cloudflare 走账号免费额度）

---

## 5. 数据、权限与安全

### 数据隔离

- 每个用户：档案、偏好、掌握度、学习事件、刷动信号、教材、通知都按 `user_id` 过滤
- 教材衍生的卡片 `visibility=private`，只有作者能看
- 包导出只含公开卡片

### 安全底线

- 密码 scrypt 加盐哈希；API 绝不返回哈希
- JWT 30 天；401 明确；管理接口需 `X-Admin-Token` 或管理员角色
- 凭据审计：源码/文档/构建产物 0 处 Key（`docs/SECURITY-CHECK.md`）
- 生产邮件配置：

```env
SMTP_HOST=smtp.example.com
SMTP_PORT=587
SMTP_USER=
SMTP_PASSWORD=
SMTP_FROM=no-reply@example.com
SMTP_TLS=true
```

### 来源核验与联网检索

- `SEARCH_PROVIDER=wikipedia`（免 Key）；也支持 tinyfish / tavily / brave / serper（自带 Key）
- 链接状态：`reachable` / `blocked` / `unreachable` / `unverified`
- 界面明确写「链接可访问 ≠ 事实正确」；不承诺答案一定正确

### 数据表（25 张）

见第 3 节；迁移：`alembic upgrade head`（本地 SQLite 自动补列，生产走 Alembic）。

---

## 6. 学习引擎怎么算

- 测验判分：答对 → 掌握度 +8，记录尝试与复习日期（1/3/7/14/30/60 天）
- 解释评估：模型或离线规则给「理解证据」，不把「读过」算成「会」
- 刷动信号 → 学习脉冲：可见比例、停留、快速划走、是否点开 → 难度目标、主题权重、探索开关
- Feed 排序是可解释规则：目标匹配、掌握度缺口、前置缺口、复习到期、质量、多样性、探索
- 刷动不污染掌握度：只有测验/解释能提升掌握度

---

## 7. 测试与构建

```powershell
# 后端测试
cd backend
$env:PYTHONPATH='.'
.\.venv\Scripts\python.exe -m pytest -q
# 174 passed

# 前端
cd frontend
npm run typecheck
npm run build
```

- 174 个后端测试：账户/验证码/重置、认证 401、跨用户隔离、Feed 分页与去重、评论树、@人格、长期记忆、
  AI 关系与互聊、测验、目标解析、解释评估、通知、管理权限、Prompt 版本、UTC 时间、失败降级、
  Provider 协议（OpenAI/Anthropic/Ollama 请求体与流式解析、错误分类、Key 脱敏）、本机配置、
  SSRF、CSRF、包格式/幂等/私有不导出、RLS 静态检查
- 规格：`openspec validate --specs --strict` → 18 passed

---

## 8. 生产部署（PostgreSQL + pgvector + RLS）

```powershell
cd deploy
copy .env.example .env     # 改掉所有 change-me
docker compose up -d --build
```

- 后端：`DATABASE_URL=postgresql+psycopg://...`，Alembic 到 head
- 本机 Provider 配置挂在 `shuaxue_local_config:/app/data`，重建容器不丢 Key
- RLS：策略写在迁移里；**本机没有 Docker/PostgreSQL，尚未实际执行验证**，不声称已验证

### 部署后必须验证

1. `/api/health`：数据库方言、RLS 状态、AI provider、离线模式
2. 两个账号交叉读取，确认 RLS 真的挡住
3. Provider 设置页在容器里可用（需要真实 `ADMIN_TOKEN`）
4. 备份/恢复演练一次

### Cloudflare / Wrangler

- Wrangler 4.172.1 已安装并登录（**登录状态只在本机**，不属于仓库）
- Cloudflare Pages 不能直接跑 FastAPI；后端仍需 VPS 或托管容器

### 备份与恢复

- SQLite：直接复制 `backend/shuaxue.db`（停机时）
- Postgres：`pg_dump` 定时备份；恢复前先跑 Alembic
- `local_config.json` 是用户自己的 Key，按用户要求单独备份，不进镜像

### 监控

- `/api/health`、生成日志（provider/latency/cost/success/error）
- 管理后台：成本汇总、失败率、内容报告

### 托管建议

- 小规模：单 VPS + Docker Compose + Nginx
- 需要弹性：Railway / Fly / Render（注意持久卷与 pgvector 支持）

---

## 9. 已知限制 / TODO（不伪装完成）

1. **没有正式压测**：当前是 SQLite 本机单进程；容量数字只是工程估计
2. **RLS 未在本机执行**：没有 Docker/PostgreSQL，只有静态检查与迁移
3. **无发送频率限制**：验证码/登录可被滥用，生产需限流
4. **邮箱未验证也能用**：未限制敏感操作
5. **凭据在 users 表**：已 scrypt，但生产建议拆独立凭据表
6. **多进程写本机配置**：`threading.Lock` 只保证单进程；多 worker 需外部锁
7. **人格 prompt 无静态审查**：恶意包可能塞越权指令
8. **包无版本升级**：同 id 内容更新不会自动更新已导入卡片
9. **无 KYC/支付**：退款页写明当前免费、不自动扣费
10. **法律文本是模板**：不是法律意见，上线前需专业审阅
11. **AI 内容可能错**：来源标 unverified，界面已提示
12. **无 git 仓库/CI**：本机未装 git，发布前按第 13 节初始化
13. **Anthropic 模型名需自填**：不同账号可用模型不同，不设默认
14. **Windows 文件权限有限**：`chmod 0600` 在 Windows 上只是尽力

---

## 10. OpenSpec

- 已归档变更：
  - `openspec/changes/archive/2026-12-08-shuaxue-mvp/`
  - `openspec/changes/archive/2026-12-09-adaptive-feed-pulse/`
  - `openspec/changes/archive/2026-12-09-persona-memory-materials-track/`
  - `openspec/changes/archive/2026-12-09-source-grounding/`
  - `openspec/changes/archive/2026-12-09-accounts-legal/`
  - `openspec/changes/archive/2026-12-09-email-verification/`
  - `openspec/changes/archive/2026-12-09-byo-key-setup/`
  - `openspec/changes/archive/2026-12-09-pluggable-ai-providers/`
  - `openspec/changes/archive/2026-12-09-content-packs/`
  - `openspec/changes/archive/2026-12-09-pack-catalog/`
  - `openspec/changes/archive/2026-12-10-long-term-memory/`
- 主规格：`identity-access`、`feed-experience`、`ai-content`、`learning-engine`、`experience-ui`、`platform-ops`、`adaptive-feed`、`persona-continuity`、`textbook-import`、`topic-track`、`source-verification`、`web-grounding`、`content-reporting`、`account-auth`、`legal-policies`、`local-ai-setup`、`ai-providers`、`content-packs`、`long-term-memory`
- 校验：`openspec validate --specs --strict` → **19 passed**
- 架构决策记录在对应归档目录的 `design.md`

规格与实现不一致时，以 OpenSpec 为准更新；本 README 是运行手册。

---

## 11. 品牌与设计

- 原创 Logo（翻动卡片 + 火花）、名称「刷学 / Scroll2Learn」，未复制第三方商标或视觉资产
- 色彩：Iris `#4F46E5` + Tangerine `#FF7A45`；浅色暖白 `#F7F6F2` / 深色近黑 `#0C0D12`
- 圆角卡片 20px、胶囊按钮、两级阴影；系统中文字体栈，无外链字体
- ADHD-friendly：字号 4 档、慢刷每 6 篇暂停、短/长内容切换、继续上次滚动位置、不制造 FOMO
- 主题、字号、节奏都持久化到用户档案

---

## 12. 成本与诚实性

- AI 调用有每日预算，默认 2 USD；超预算降级到离线引擎
- 成本按可配置单价估算，管理后台展示真实汇总
- AI 点赞/评论数与真实用户数**分开显示**；没有伪造真实用户、活跃度或来源
- 无 Key 时明确标注离线引擎，不把模板结果伪装成模型输出

---

## 13. 开源发布清单

已完成：

- [x] `LICENSE`：Apache License 2.0
- [x] 示例内容许可：CC-BY-4.0（写在每个包的 `license` 字段）
- [x] `.gitignore` 覆盖 `.env`、`local_config.json`、`*.db`、`node_modules`、`.next`、`.venv`
- [x] 凭据审计：源码 / 文档 / 构建产物 0 处 Key（`docs/SECURITY-CHECK.md`）
- [x] 官方起步包 3 个（人格 + 知识），可一键导入
- [x] 包格式规范 `docs/PACK-FORMAT.md`（对外可引用）

本机还没装 git，所以仓库尚未初始化。装好 git 后执行：

```powershell
cd <仓库目录>
git init
git add -A
git commit -m "Initial commit: Scroll2Learn local-first MVP (Apache-2.0)"
# 然后在 GitHub 新建空仓库再：
# git remote add origin <仓库地址>
# git push -u origin main
```

提交前自查（必须全部为空输出）：

```powershell
git grep -nE "gsk_|sk-[A-Za-z0-9]{10,}|CF_API_TOKEN|TINYFISH_API_KEY"
git status --short
```

注意：

- 不要把 `backend/.env`、`backend/local_config.json`、`*.db` 提交上去（已在 `.gitignore`）
- 官方包里不要放未经核验来源的「事实断言」；来源统一标 `unverified`
- 别人提交的包要按 `docs/PACK-FORMAT.md` 校验后再进 `app/pack_catalog/`

---

## 14. 多语言与上下文预算

- 界面语言：中文 / English 切换（lib/i18n.tsx），登录页、侧边栏、首页、Provider、包页已双语
- 语言保存在 localStorage（shuaxue_lang），不跟随账号
- 提示词预算：AI_PROMPT_BUDGET_TOKENS=6000、AI_MESSAGE_MAX_CHARS=4000，超长自动截断，保留 system + 最新轮次，避免上游 400 或卡死
- 截断后可读：被裁内容以「…（这段内容过长，已截断）」标记

---

## 15. 长期记忆（事件 / 检索 / 巩固 / 遗忘）

| 能力 | 实现 |
|---|---|
| 事件流 | `memory_events`：每次人格回复写一条（人格、帖子、主题、摘要、来源、权重、向量） |
| 语义检索 | 配置 `AI_EMBEDDING_MODEL` 时用真实 embedding（Ollama `/api/embeddings` 或 OpenAI 兼容 `/embeddings`）；否则退回 128 维哈希向量。余弦 0.7 + 30 天半衰期 0.2 + 权重 0.1 |
| 巩固 | `user_models`：关键词启发式提取偏好与主题，生成「长期印象」摘要 |
| 遗忘 | 权重按 0.98/天衰减；权重 <0.12 且 >120 天删除；最多保留 500 条 |
| 权限 | `/memory` 页面与 `/api/memory` 接口只返回本人；可删除单条、全部忘掉、手动整理 |

限制（不伪装）：

- 未配置 embedding 模型时用哈希向量（近似检索，同义不同词可能不命中）；配置后自动切换，失败自动回退，表结构不变
- 偏好标签是关键词启发式，可能误判；用户可以删除记忆或全部忘掉
- 本地 SQLite 在应用层算余弦；部署 Postgres 后可加 pgvector 索引（`memory_events.embedding` 已存向量）

```text
GET    /api/memory              本人用户模型 + 事件列表
DELETE /api/memory/{id}         删除单条
POST   /api/memory/forget        全部忘掉
POST   /api/memory/consolidate   立即整理（触发衰减）
```

### 检索质量：哈希 vs 真实 embedding

脚本 `backend/scripts/embedding_benchmark.py` 用 10 组「同义不同词」的记忆做 hit@1 / hit@3 测试，
不碰应用数据库（临时库）。

| 模式 | hit@1 | hit@3 | 样本 |
|---|---|---|---|
| `hash128` + 混合打分（默认） | **0.20** | **0.20** | 10 |
| `nomic-embed-text` + 混合打分 | **0.20** | **0.20** | 10 |

混合打分 = 0.45 向量余弦 + 0.35 字面 bigram 覆盖率 + 0.12 时间衰减 + 0.08 权重。
加入字面打分后哈希从 0.10 提升到 0.20；真实模型在这组「纯同义、无共享字面」的测试集上仍然没有优势。

实测环境：Ollama 0.40.21 便携版 + `nomic-embed-text`（768 维、274MB、CPU）。
结论：**在这 10 组同义表达上，真实模型并不比哈希更好**。可能原因：
1) 测试集刻意只用同义、无共享字面，nomic 的相似度分布偏平（跨主题余弦也有 0.6+）；
2) 需要更强的多语言 embedding（如 bge-m3）或混合「向量 + 字面 BM25」打分；
3) nomic 的 query/document 前缀已加，但模型对中文短句的能力有限。

所以默认仍不启用真实 embedding；接入代码和回退逻辑已就绪，等换更强模型或做混合打分后再打开。

哈希基线只有 0.10，说明**只靠字符哈希几乎检索不到同义表达**——这正是为什么必须配真实 embedding。
配置后重跑同一脚本即可得到对比：

```powershell
cd backend
$env:AI_EMBEDDING_MODEL='nomic-embed-text'   # Ollama；或 text-embedding-3-small（OpenAI）
.\.venv\Scripts\python.exe scripts\embedding_benchmark.py
```

### 把旧记忆换成新向量

```powershell
cd backend
.\\.venv\\Scripts\\python.exe scripts\\backfill_embeddings.py --dry-run   # 先看会改多少
.\\.venv\\Scripts\\python.exe scripts\\backfill_embeddings.py             # 真正重算
```

- 幂等：已经是当前向量的事件不会被重复改写
- 离线也能跑：没有模型时保持哈希，不会报错

### 本地 Ollama embedding（不需要聊天 Provider）

```powershell
# 1) 下载便携版 Ollama（无需管理员）
#    https://github.com/ollama/ollama/releases  -> ollama-windows-amd64.zip
# 2) 后台运行
.\tools\ollama\ollama.exe serve
# 3) 拉一个小的 embedding 模型（约 274MB，CPU 可跑）
.\tools\ollama\ollama.exe pull nomic-embed-text
```

```env
AI_EMBEDDING_MODEL=nomic-embed-text
AI_EMBEDDING_BASE_URL=            # 留空 = http://127.0.0.1:11434
```

- 只要配了 `AI_EMBEDDING_MODEL`，**不需要**在 `/setup` 里配置聊天 Provider，embedding 会直接走本地 Ollama。
- 拉取失败常见原因：本机代理把模型 CDN 域名解析成 `198.18.x` 假 IP，Ollama 判定「非公网地址」拒绝下载。
  这时需要关掉/放行该域名，或换一台不带代理的网络再 `ollama pull`。
- 拉取成功后再跑 `scripts/embedding_benchmark.py`，就能得到真实模型的 hit@1 / hit@3 对比。
