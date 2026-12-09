# Design: 自适应学习脉冲

## Context

现有 Feed 只在详情页记录 `view`，点赞/评论/收藏记录参与信号；`feed_impressions` 只用于去重。用户大部分时间只刷不点，因此推荐无法解释「为什么这篇被划走、那篇停了 20 秒」。本设计在不新增模型成本的前提下，把逐卡行为变成可解释的兴趣/难度信号，并明确与掌握度隔离。

## Goals / Non-Goals

**Goals：**
- 不点开也能得到一个知识单元（卡片一句话重点）。
- 记录可见比例、累计停留、快速划走、点开、重复曝光。
- 生成持久化「学习脉冲」，驱动难度、主题、探索与推荐理由。
- 所有信号私有隔离，生产 RLS。
- 刷动不污染掌握度。

**Non-Goals：**
- 不用停留时间推断「已掌握」。
- 不训练复杂推荐模型；MVP 用可解释规则。
- 不新增外部 AI 调用成本。
- 不做眼动、心率或摄像头；只用可见性与停留。

## Decisions

### D1. 行为分层：信号 → 脉冲 → 排序
```
卡片可见性/停留/点开
  → POST /feed/signals（批量、最多 50）
  → feed_signals（原始事件，user_id 隔离）
  → user_pulses（可解释聚合，持久化）
  → recommender 难度/主题/探索
  → feed 卡片理由 + AI 观察条
```
- 原始信号保留，便于回溯与调阈值；脉冲可重算。
- 备选：直接改推荐分数。放弃原因：不可解释、无法测试。

### D2. 客户端采样
- 使用 `IntersectionObserver`，阈值 `[0, .25, .5, .75, 1]`。
- 只有 `intersectionRatio >= 0.5` 且 `document.visibilityState === 'visible'` 才累计。
- 250ms tick 累加；卡片离开 50% 或页面隐藏时结算。
- 深度停留 20s 时发一次 checkpoint（避免用户一直停在一张卡却不产生信号）。
- 点开卡片立即上报 `opened=true`；SPA 跳转前用 `fetch(..., {keepalive:true})` 兜底。
- 前端批量：每 8–12 秒或队列 ≥ 6 条；`pagehide` / `visibilitychange:hidden` 强制 flush。
- 备选：每张卡退出就单发。放弃原因：请求太多、耗电；批量更接近信息流产品。

### D3. 分类阈值
| 条件 | action |
|---|---|
| `opened=true` | `tap` |
| `visible_ms >= 20000 && max_ratio >= .5` | `deep` |
| `visible_ms >= 5000` | `skim` |
| `visible_ms < 1500 && max_ratio < .25` | `quick_skip` |
| 其他 | `skip` |

- 快速划走额外参考 `scroll_speed > 400 px/s`；即使停留 1.5s 也可能 `quick_skip`。
- 所有阈值集中在 `backend/app/services/pulse.py`，便于调参。

### D4. 脉冲聚合
最近 60 条信号（按时间倒序），权重：
```
tap +5, deep +4, skim +1.5, skip -1.5, quick_skip -2.5
recency_weight = 0.92 ** index
```
按 `Post.topic` 聚合 → `interests`（归一化到 -1..1）；按 `Post.type` 聚合 → `type_affinity`。

- `pace`：非 tap 信号 `visible_ms` 的中位数；<4s `fast`，<12s `balanced`，否则 `deep`。
- `difficulty_target`：从用户水平（beginner=1/intermediate=2/advanced=3）起；
  - 高难度（≥3）样本 ≥3 且 quick_skip 比例 >60% → -1；
  - 高难度 deep 比例 >50% → +1；
  - clamp 1..4。
- `focus_topic`：`interests` 最大正值；没有正值为「探索中」。
- `exploration`：最近 20 条信号中单一主题占比 >60%。
- 摘要只写真实计数：
  - 「你在『X』停留更久」；
  - 「最近中位停留 X 秒，刷得偏快」；
  - 「连续快速划走高难度内容，下一批降难度」；
  - 「单一主题占比高，下一批换一个领域」。
- `signal_count < 3` 时 `confidence=low`，摘要明确「样本还不够」。

### D5. 排序公式
在原规则推荐基础上追加：
```
+ 0.16 * topic_affinity[post.topic]
+ 0.05 * type_affinity[post.type]
+ 0.10 * difficulty_fit(target, post.difficulty)
+ exploration_bonus
```
- `difficulty_fit = 1 - |post.difficulty - target| / 4`。
- 探索：若 `exploration=true`，焦点主题 -0.04，非焦点主题 +0.03；批次多样性上限从每主题 4 篇降到 2 篇。
- `quick_skip` 惩罚已进入主题负亲和；不会永久拉黑。
- 旧信号（>30 天）不参与聚合。

### D6. 理由优先级
1. 复习到期；
2. 前置缺口；
3. 学习目标；
4. 脉冲（停留/跳过/探索/难度）；
5. 主题兴趣；
6. 默认。

脉冲理由模板必须引用真实变量：`focus_topic`、`difficulty_target`、`skip_count`、`deep_count`、最近 deep 帖子标题/秒数。禁止随机化。

### D7. 数据模型
`feed_signals`：
```
id UUID PK
user_id UUID FK users
post_id UUID FK posts
session_id VARCHAR(64)
position INT
visible_ms INT
max_ratio FLOAT
scroll_speed FLOAT
opened BOOL
action VARCHAR(16)   # tap/deep/skim/skip/quick_skip
created_at/updated_at
INDEX (user_id, created_at), (post_id)
```
`user_pulses`：
```
user_id UUID PK FK users
focus_topic VARCHAR(64)
pace VARCHAR(16)
difficulty_target INT
signal_count INT
skip_count INT
deep_count INT
exploration BOOL
summary TEXT
interests JSON
type_affinity JSON
confidence VARCHAR(16)
updated_at
```
- RLS 策略：`user_id = NULLIF(current_setting('app.user_id', true), '')::uuid OR app.role=admin`。
- 备选：只存聚合不存原始信号。放弃原因：无法测试/调阈值/解释。

### D8. API
- `POST /api/feed/signals`
  - body `{ items: SignalItem[], session_id? }`，最多 50 条。
  - 非法 item 跳过，返回 `{recorded, ignored, pulse, hint}`。
  - 不写掌握度，只写信号与脉冲。
- `GET /api/feed` 增加 `pulse`。
- `GET /api/feed/pulse` 返回当前脉冲（前端刷新用）。

### D9. 前端
- `PostCardData` 增加 `key_point`；卡片显示「💡 一句话重点」，没有则回退摘要。
- `PostCard` 增加可选 `onSignal`，只在首页启用；学习页/收藏页不采样。
- 首页顶部「AI 观察」条：焦点主题、刷速、目标难度、真实摘要、样本数；`signal_count=0` 时显示空状态。
- 上报队列用 `useRef`；不触发额外 React 渲染；收到 pulse 后更新观察条。

### D10. 安全与隐私
- 信号只用于当前用户推荐；不出现在公开内容。
- 不记录页面内滚动轨迹、鼠标轨迹、键盘或文本内容。
- 管理后台只显示聚合数量，不显示用户原始停留明细。
- 生产 RLS；SQLite 用应用层过滤 + 测试。

## Risks / Trade-offs

- [停留被误当掌握] → 掌握度只由测验/解释/复习更新；测试断言深度停留不改变 mastery。
- [快速划走导致过滤气泡反转] → 负亲和有上限、30 天窗口、探索加成；每批保持多主题。
- [后台标签页时间污染] → `visibilityState` 暂停计时。
- [SPA 跳转丢信号] → 点开立即上报 + `keepalive` fetch + `pagehide` flush。
- [RLS 影响聚合] → 信号与脉冲都带 user_id；预算/管理聚合另用 admin 会话。
- [阈值太敏感] → 阈值集中常量，测试覆盖边界；后续可按真实数据调整。

## Migration Plan

1. 新表由 SQLite 启动 `create_all` 自动创建；生产用 Alembic `0003`。
2. `0003` 创建 `feed_signals`、`user_pulses` 索引与 RLS；SQLite 跳过 RLS。
3. 旧用户无脉冲时按空脉冲处理，首次信号后生成。
4. 回滚：drop 两张表与策略；旧 Feed 仍可运行（无 pulse 字段时前端降级）。

## Open Questions

- 是否需要「不感兴趣」显式按钮（长按/点按）？当前先不做，避免增加交互负担。
- 后续是否用脉冲生成 LLM 观察摘要？当前不调用模型，保持零成本与可解释。
