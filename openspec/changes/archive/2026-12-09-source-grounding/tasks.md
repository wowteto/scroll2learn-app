# Tasks: 来源核验与联网检索

## 1. 数据与迁移
- [x] 1.1 `post_sources` 核验字段（domain/status/http/verified_at/error）
- [x] 1.2 `content_reports` 表（user/post/reason/detail/status）+ 索引
- [x] 1.3 Alembic `0006` + PostgreSQL RLS（reports）
- [x] 1.4 SQLite 启动补列
- [x] 1.5 RLS 静态测试

## 2. 来源核验
- [x] 2.1 `source_verifier`：空 URL/unreachable/reachable/blocked，并发 + 超时 + 系统代理
- [x] 2.2 `POST /admin/sources/verify`（全部/单篇），返回真实计数
- [x] 2.3 帖子详情返回核验字段
- [x] 2.4 UI 来源 badge + 「链接可访问 ≠ 事实正确」

## 3. 联网检索
- [x] 3.1 配置 `SEARCH_PROVIDER/SEARCH_API_KEY`
- [x] 3.2 维基百科检索（免 Key）返回真实标题/URL/摘要
- [x] 3.3 Tavily/Brave/Serper 适配
- [x] 3.4 `GET /admin/sources/search?q=` + 管理后台检索测试
- [x] 3.5 生成来源约束函数（只保留检索 URL）

## 4. 内容报告
- [x] 4.1 `POST /posts/{id}/report`（私有）
- [x] 4.2 `GET /admin/reports` + 待处理数量
- [x] 4.3 报告>=3 的帖子推荐降权
- [x] 4.4 帖子详情「内容有误」Dialog

## 5. 验证
- [x] 5.1 pytest：核验状态、检索无 Key/空结果、报告隔离、降权
- [x] 5.2 实际核验现有来源并记录结果
- [x] 5.3 typecheck + build
- [x] 5.4 浏览器：来源 badge、报错、管理核验/检索
- [x] 5.5 OpenSpec 严格校验 + 归档
- [x] 5.6 README / progress log
