# Tasks: 刷学 MVP

## 1. 项目骨架与开发环境
- [x] 1.1 创建 `backend/`（FastAPI 应用结构、配置、日志、请求 ID 中间件）
- [x] 1.2 创建 `frontend/`（Next.js App Router、TypeScript strict、Tailwind、依赖安装）
- [x] 1.3 创建 `.env.example`、`README.md`、本地一键启动脚本（PowerShell）
- [x] 1.4 确认 Node/Python 全路径可用并在脚本里使用（不依赖全局 PATH）

## 2. 数据库与数据模型
- [x] 2.1 定义全部 SQLAlchemy 模型与索引（users、profiles、personas、posts、sources、comments、reactions、nodes、edges、post_knowledge、mastery、events、impressions、preferences、generation_logs、prompt_templates、notifications、quiz_attempts）
- [x] 2.2 SQLite 本地自动建表 + 首次 seed
- [x] 2.3 Alembic 初始迁移（PostgreSQL 兼容，含 pgvector 扩展）
- [x] 2.4 RLS 迁移（私人表策略 + `app.user_id` 会话变量；SQLite 跳过）

## 3. 认证、资料与权限
- [x] 3.1 匿名登录 `POST /api/auth/anonymous` + JWT 依赖
- [x] 3.2 当前用户/资料读取与更新
- [x] 3.3 管理员鉴权依赖
- [x] 3.4 跨用户隔离辅助函数与测试

## 4. 种子内容与知识图谱
- [x] 4.1 编写 6 个领域、≥24 篇高质量中文种子帖子（含来源、学习目标、核心点、讨论问题）
- [x] 4.2 编写 5 个 AI 人格与知识节点/边
- [x] 4.3 编写 2-4 个知识测验（每领域至少 1 个节点）
- [x] 4.4 seed 服务：幂等写入、封面配置、AI 标注

## 5. Feed 与帖子 API
- [x] 5.1 `GET /api/feed` 游标分页、主题筛选、搜索、曝光去重、推荐理由
- [x] 5.2 `GET /api/posts/{id}`、点赞/收藏切换、计数分离（AI/真实）
- [x] 5.3 话题列表与推荐原因生成
- [x] 5.4 Feed 去重与分页测试

## 6. 评论与 AI 人格
- [x] 6.1 评论树 API（发布、列表、多层回复、@人格解析）
- [x] 6.2 人格回复生成（离线引擎 + Provider 路径）、2-4 条、去重
- [x] 6.3 AI 总结接口
- [x] 6.4 流式回复 SSE 接口与降级
- [x] 6.5 评论树与 @人格测试

## 7. AI Provider 与 Prompt
- [x] 7.1 OpenAI-compatible Provider（OpenAI/DeepSeek/Qwen/Cloudflare 预设）
- [x] 7.2 任务模型路由、超时/重试/降级
- [x] 7.3 Prompt 模板文件加载、版本化、DB upsert
- [x] 7.4 生成日志（Token/延迟/成本/成功失败）
- [x] 7.5 Provider 无密钥与失败路径测试

## 8. 学习引擎
- [x] 8.1 学习事件记录与证据分层
- [x] 8.2 学习目标解析 + 学习计划
- [x] 8.3 测验提交、判分、掌握度与复习日期
- [x] 8.4 掌握度面板、待复习列表、知识图谱数据
- [x] 8.5 推荐读取掌握度/复习/前置缺口
- [x] 8.6 测验与掌握度测试

## 9. 通知与设置
- [x] 9.1 通知列表/已读（AI 回复、复习提醒）
- [x] 9.2 人格启用/语气设置、主题/字号/节奏偏好
- [x] 9.3 设置持久化与读取

## 10. 前端 UI
- [x] 10.1 design tokens、全局样式、浅/深色主题
- [x] 10.2 品牌 Logo、AppProvider、API hooks、匿名自动登录
- [x] 10.3 首页：双列瀑布流、骨架、无限滚动、下拉刷新、筛选、搜索、慢刷模式
- [x] 10.4 帖子详情：正文、学习目标、核心点、来源、AI 标注、点赞/收藏
- [x] 10.5 评论区：树、输入、@人格、AI 回复、总结
- [x] 10.6 学习页：目标输入、计划、测验、复习
- [x] 10.7 我的页：资料、掌握度、图谱、收藏、连续天数、字号
- [x] 10.8 消息页、人格设置、管理后台
- [x] 10.9 PWA manifest/service worker/离线状态
- [x] 10.10 空/错/加载状态与可访问性

## 11. 测试与验证
- [x] 11.1 后端 pytest 全通过
- [x] 11.2 `npm run typecheck` 与 `npm run build` 通过
- [x] 11.3 启动后端+前端，真实浏览器走通闭环（匿名→刷→详情→评论→AI 回复→测验→推荐）
- [x] 11.4 移动端宽度与深色主题手工验收
- [x] 11.5 `openspec validate shuaxue-mvp --strict`

## 12. 部署与文档
- [x] 12.1 后端/前端 Dockerfile 与 `deploy/docker-compose.yml`
- [x] 12.2 生产环境变量、迁移、备份/恢复说明
- [x] 12.3 监控/日志/成本日报说明
- [x] 12.4 在 `progress/log.md` 记录完成内容、未完成项与风险
- [x] 12.5 归档 OpenSpec 变更（实现与验证完成后）
