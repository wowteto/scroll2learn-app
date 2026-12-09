# Proposal: 来源核验与联网检索

## Why

AI 会编造来源，链接能打开也不等于事实正确。用户需要知道每个来源是否可访问、是否经过检索、哪些内容还没核验；系统也需要一个可替换的联网检索层，把「搜索片段 → 生成 → 引用」串起来，而不是让模型凭记忆写。

## What Changes

- **来源健康核验**：给每条 `post_sources` 记录域名、HTTP 状态、核验时间与状态（未核验/可访问/打不开）；管理后台一键核验，帖子详情显示真实状态。
- **明确的信任标签**：UI 区分「链接可访问」「打不开」「未核验」「用户教材」，并固定提示「链接可访问 ≠ 事实正确」。
- **联网检索适配器**：默认用免 Key 的维基百科检索；可配置 Tavily / Brave / Serper。返回真实标题、URL、摘要，供未来生成使用。
- **管理后台检索测试**：输入查询，查看真实联网结果；不把搜索结果伪装成已生成知识。
- **内容报错**：用户可报告「来源不对/内容有误」，写入私有 `content_reports`；管理员可查看待处理。
- **生成约束**：联网生成草稿只能引用检索结果中的 URL，不得新增来源；无检索结果时明确拒绝或标注未核验。
- 新增 `content_reports` 表、`post_sources` 核验字段、Alembic `0006` + RLS。

## Capabilities

### New Capabilities
- `source-verification`: 来源健康核验、状态展示、信任边界与管理核验。
- `web-grounding`: 可替换联网检索、真实摘要、来源约束与无结果降级。
- `content-reporting`: 用户报错、私有隔离与管理查看。

### Modified Capabilities
无。

## Impact

- 后端：models、0006 迁移、sources/search 服务、admin 路由、post detail 序列化、报告接口。
- 前端：帖子详情来源 badge/报错入口；管理后台核验与检索面板。
- 环境变量：`SEARCH_PROVIDER=wikipedia|tavily|brave|serper|none`，`SEARCH_API_KEY`。
- 不新增模型调用（核验与搜索为 HTTP）；联网生成只在管理员触发时使用。
