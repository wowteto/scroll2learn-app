# Proposal: 用「刷」的行为驱动学习脉冲与推送

## Why

用户不会点开每一篇帖子；现在的系统只在详情页、点赞、评论、测验时学习。结果首页只能靠「已曝光」去重，无法理解用户其实在快速划走、在某一篇停了 20 秒、还是点开又退出。要真正像刷小红书一样，就必须让停留、划走、点开、反复看成为可解释的推荐信号，同时绝不把「刷得久」误判成「已掌握」。

## What Changes

- 信息流卡片直接展示「一句话知识点」，即使不点开也能获得一个可记忆的知识单元。
- 前端逐卡记录可见比例、累计停留、快速划走、点开、同一篇反复出现；页面隐藏/离开时暂停计时。
- 新增批量刷动信号 API，写入私有 `feed_signals`，并生成/更新 `user_pulses`。
- 新增「学习脉冲」引擎：主题兴趣、内容类型偏好、刷速、难度目标、探索需求、真实观察摘要。
- 推荐排序接入脉冲：主题亲和、难度匹配、快速划走惩罚、防信息茧房探索；推荐理由引用真实停留/跳过。
- 首页展示「AI 观察」条：用真实信号说明下一批为什么这样推，并明确「停留只算兴趣，掌握仍来自测验/解释/复习」。
- 生产 PostgreSQL 为 `feed_signals`、`user_pulses` 增加 RLS；所有信号按 `user_id` 隔离。
- 补充后端测试（分类、降难度、隔离、掌握度不被刷动污染）和前端可见性采样。

## Capabilities

### New Capabilities
- `adaptive-feed`: 刷动采样、学习脉冲、难度/兴趣自适应排序、可解释推送与隐私。

### Modified Capabilities
无（现有 `feed-experience` 的曝光去重与推荐理由保持不变，本次新增的是「行为信号 → 脉冲 → 推送」子系统）。

## Impact

- 新增表：`feed_signals`、`user_pulses`；Alembic `0003`；RLS 策略。
- 新增 API：`POST /api/feed/signals`，`GET /api/feed` 增加 `pulse` 字段。
- 后端：`models.py`、`services/pulse.py`（新）、`recommender.py`、`routers/feed.py`、`serializers.py`、`seed` 不涉及。
- 前端：`PostCard` 可见性采样与「一句话知识点」；`app/page.tsx` 批量上报与「AI 观察」条；类型定义。
- 不新增外部模型调用；脉冲是本地可解释算法，成本为 0。
