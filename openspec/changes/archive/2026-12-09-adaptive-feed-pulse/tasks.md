# Tasks: 自适应学习脉冲

## 1. 数据与迁移
- [x] 1.1 `feed_signals`、`user_pulses` SQLAlchemy 模型、索引
- [x] 1.2 Alembic `0003` 建表 + 索引 + PostgreSQL RLS 策略
- [x] 1.3 私有表清单加入 RLS 静态测试

## 2. 脉冲引擎
- [x] 2.1 行为分类函数（tap/deep/skim/skip/quick_skip）
- [x] 2.2 最近 60 条信号聚合：主题亲和、类型偏好、刷速、难度目标、探索
- [x] 2.3 脉冲摘要与置信度（低样本不夸大）
- [x] 2.4 持久化 `user_pulses`，空用户安全降级

## 3. API
- [x] 3.1 `POST /feed/signals` 批量校验、非法条目跳过、返回 pulse
- [x] 3.2 `GET /feed` 返回 pulse，卡片增加 `key_point`
- [x] 3.3 `GET /feed/pulse` 刷新接口
- [x] 3.4 跨用户隔离（应用层 + RLS）

## 4. 推荐
- [x] 4.1 排序加入主题亲和、类型偏好、难度匹配、探索加成
- [x] 4.2 探索时降低单主题上限并混入其他领域
- [x] 4.3 脉冲理由引用真实停留/跳过/难度，不编造
- [x] 4.4 刷动不改变 mastery（测试断言）

## 5. 前端
- [x] 5.1 PostCard 增加「一句话重点」
- [x] 5.2 逐卡可见性/停留采样，后台暂停，20 秒 checkpoint
- [x] 5.3 批量上报队列、8–12 秒 flush、pagehide keepalive、点开立即上报
- [x] 5.4 首页「AI 观察」条（焦点主题/刷速/难度/样本数/停留≠掌握）
- [x] 5.5 收到新 pulse 后更新观察条

## 6. 测试与验证
- [x] 6.1 pytest：分类边界、批量 API、非法条目、隔离、难度下调、探索、mastery 不变
- [x] 6.2 前端 typecheck + build
- [x] 6.3 真实浏览器：刷动 → 信号 → 观察条变化 → 下一批理由
- [x] 6.4 390px 移动端布局
- [x] 6.5 `openspec validate adaptive-feed-pulse --strict`
- [x] 6.6 更新 README / progress log，归档变更
