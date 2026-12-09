# 刷学包格式（persona-pack / topic-pack）

> 版本：`shuaxue-pack` v1 · 2026-12
> 目标：让「AI 教学人格」和「知识主题」能像文件一样被复制、分享、fork。

一个包就是一个 JSON 文件。仓库、论坛、网盘、gist 都能放；不含任何 Key、用户数据或私人材料。

## 顶层结构

```json
{
  "format": "shuaxue-pack",
  "version": 1,
  "kind": "persona",        // persona | topic
  "name": "包的名字",
  "author": "作者（可选）",
  "license": "CC-BY-4.0",
  "description": "一句话说明（可选）",
  "exported_at": "2026-12-09T00:00:00+00:00",
  "data": { }
}
```

校验规则：

- `format` 必须等于 `shuaxue-pack`
- `version` 只支持 `1`
- `kind` 只能是 `persona` 或 `topic`
- 导入是**幂等**的：人格按 `key`、节点按 `slug`、卡片按「标题 + 领域」去重

## persona 包

```json
{
  "format": "shuaxue-pack",
  "version": 1,
  "kind": "persona",
  "name": "例子教练",
  "data": {
    "personas": [
      {
        "key": "example-coach",
        "name": "例子教练",
        "emoji": "🎯",
        "style": "teacher",
        "system_prompt": "你是例子教练，先给一个生活例子，再给一句结论。"
      }
    ]
  }
}
```

| 字段 | 必填 | 限制 |
|---|---|---|
| `key` | 是 | 小写字母/数字/`-`/`_`，2–32 字符，全局唯一 |
| `name` | 是 | ≤ 48 字符 |
| `emoji` | 否 | 默认 🤖，≤ 16 字符 |
| `style` | 否 | 默认 `balanced`，≤ 32 字符 |
| `system_prompt` | 是 | ≤ 4000 字符 |

一个包最多 50 个人格。重名 `key` 默认跳过；需要覆盖时导入时勾选「覆盖同名 key」。

## topic 包

```json
{
  "format": "shuaxue-pack",
  "version": 1,
  "kind": "topic",
  "name": "概率入门",
  "data": {
    "nodes": [
      {
        "slug": "prob-basics",
        "name": "概率基础",
        "domain": "概率",
        "summary": "随机事件与概率的直觉。",
        "difficulty": 1,
        "quiz": {}
      }
    ],
    "edges": [
      {"from": "prob-basics", "to": "prob-bayes", "relation": "prerequisite"}
    ],
    "posts": [
      {
        "title": "为什么抛硬币十次不一定五次正面",
        "summary": "用波动说明「期望」和「实际」的区别。",
        "body": "正文……",
        "type": "EXPLAIN",
        "domain": "概率",
        "topic": "概率",
        "difficulty": 2,
        "learn_goal": "理解大数定律",
        "core_points": ["期望不等于每次结果"],
        "prerequisites": [],
        "discussion_question": "你见过哪些「看起来该平均，其实会波动」的事？",
        "node_slugs": ["prob-basics"],
        "sources": [
          {"title": "示例来源", "url": "https://example.com/a", "publisher": "example"}
        ]
      }
    ]
  }
}
```

规则：

- `nodes` ≤ 200，`edges` ≤ 400，`posts` ≤ 100
- `node.slug`：小写字母/数字/`-`/`_`，2–80 字符
- `relation`：`prerequisite` / `related` / `contrast`，未知值按 `related`
- `type`：`EXPLAIN` / `HOOK` / `DEBATE` / `ADVANCED`，未知值按 `EXPLAIN`
- `sources.url` 只接受 `http(s)`，导入后标记为 `unverified`（链接可访问 ≠ 事实正确）
- 导入的卡片 `provider` 记为 `pack:<包名>`，便于追溯

## 导出

- `GET /api/packs/export?kind=persona`：当前所有人格
- `GET /api/packs/export?kind=topic&limit=50`：知识节点 + 关系 + 最多 N 张**公开**卡片
- 私有卡（教材衍生）永远不会被导出

## 导入

- 网页：`/packs` → 选 `.json` 或粘贴 JSON → 导入
- 接口：`POST /api/packs/import?overwrite=false`（只允许本机或真实管理令牌）

## 为什么这个格式这么简单

生态的门槛不是「格式有多全」，而是**别人愿意写第二个包**。所以：

- 一个文件、纯 JSON、字段少
- 默认幂等，重复导入不炸
- 导入失败时说清楚哪个字段错了
- 不携带任何人的私密数据
