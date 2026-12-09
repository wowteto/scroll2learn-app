# Design: 来源核验与联网检索

## Context

现有帖子有真实来源 URL，但没有核验状态；AI 生成来源可能造假；没有联网检索层。CF Qwen 已接通，但「模型说得像」不等于事实正确。设计目标是「可核查、可降级、可报错」，不是宣称 100% 正确。

## Goals / Non-Goals

**Goals：**
- 来源链接健康可核验、状态可见、结果持久化。
- 默认免 Key 的维基检索，商业搜索可替换。
- 生成只能引用检索结果，假 URL 丢弃。
- 用户报错、管理员复核。
- UI 明确「链接可访问 ≠ 事实正确」。

**Non-Goals：**
- 不做事实自动判定或法律级审稿。
- 不做全网爬虫、OCR、论文全文比对。
- 不把 reachable 宣传成「已验证真实」。
- 不在用户刷帖时实时联网（成本/延迟不可控）。

## Decisions

### D1. 来源核验字段
`post_sources` 增加：
```
domain VARCHAR(200)
verification_status VARCHAR(16)  # unverified/reachable/blocked/unreachable
http_status INT
verified_at DATETIME
verification_error TEXT
```
- 空 URL → `unverified`，UI 显示「来自你的教材」。
- 2xx/3xx → `reachable`；401/403/429/451 → `blocked`（站点限制自动核验）；超时/404/5xx/异常 → `unreachable`。
- 核验只代表链接健康，不代表事实正确；状态命名避免 `verified` 一词。
- 并发 5、超时 10 秒；使用系统代理与 urllib，SSL 证书失败时只做状态检查重试。

### D2. 快照与检索
`search_web(query, limit)` 返回 `title/url/snippet/provider`：
- `wikipedia`（默认，免 Key）：zh.wikipedia API，先 search 再取 extract 摘要。
- `tavily`: POST `/search`，`api_key`。
- `brave`: GET web search，`X-Subscription-Token`。
- `serper`: POST google.serper.dev，`X-API-KEY`。
- URL 必须来自 Provider 响应；摘要去 HTML。
- 无结果返回 []；商业 Provider 无 Key 抛可读错误。

### D3. 生成约束
- 新增 `grounded_draft` 服务：先检索，Prompt 中注入 `search_context`；模型输出的 sources 与检索 URL 取交集，交集为空则不发布/标未核验。
- 本变更先提供检索 API + 约束函数；不自动发布任何生成内容。
- 未来内容生成必须走该服务，禁止直接让模型凭记忆写来源。

### D4. 内容报错
`content_reports`：
```
id, user_id, post_id, reason, detail, status, created_at
```
- reason 枚举：`wrong_source` / `factual_error` / `outdated` / `other`。
- 私有 RLS；管理员 role 可读。
- 推荐降权：报告数 >=3 → 帖子 quality/排序降权，不自动删除。
- 管理后台列表。

### D5. UI
- 帖子详情来源：
  - `reachable` → 「链接可访问」绿色；
  - `unreachable` → 「打不开」红色；
  - `unverified` → 「未核验」灰；
  - 空 URL → 「来自你的教材」。
  - 固定提示「链接可访问 ≠ 事实正确」。
- 「内容有误」按钮 → Dialog（原因 + 说明）→ POST report。
- 管理后台：
  - 「核验所有来源」按钮，显示 reachable/unreachable；
  - 「联网检索测试」输入 query → 真实结果列表；
  - 待处理报告列表。

### D6. 配置
```
SEARCH_PROVIDER=wikipedia   # wikipedia|tavily|brave|serper|none
SEARCH_API_KEY=
```
- 默认 wikipedia，无需 Key；商业 Provider 需 Key。
- 前端不出现 Key。

### D7. 迁移
- `0006_source_grounding`：post_sources 字段 + content_reports + 索引 + RLS。
- SQLite 启动补 `post_sources` 列；`content_reports` 由 create_all 创建。
- 生产 RLS 对 content_reports；post_sources 公共读。

## Risks / Trade-offs

- [链接活着但内容是错的] → UI 明确区分；需人工/多源交叉；不宣称事实已证。
- [维基覆盖有限] → 可切商业搜索；无结果明确返回。
- [外链 403/反爬] → 记录 unreachable，不删除来源；管理员可换源。
- [核验慢] → 并发 + 超时；管理触发而非刷帖实时。
- [用户恶意报告] → 报告私有、阈值降权、人工复核，不自动删除。
- [法律/版权] → 只存链接与摘要，不抓全文再分发。

## Migration Plan

1. `alembic upgrade head` → 0006。
2. SQLite 启动补列。
3. 现有来源全部初始 `unverified`；管理员核验后更新。
4. 回滚：drop content_reports/列；前端在字段缺失时降级为未核验。
