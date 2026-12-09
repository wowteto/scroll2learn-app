# Proposal: 人格包 / 知识包标准（content-packs）

## Why

本地开源拿不到「数据垄断」型护城河。唯一还能长出来的壁垒是**生态**：
别人愿意写、愿意分享「AI 教学人格」和「知识主题」，并且用你的格式。

现在产品里人格是 5 个写死的种子，知识是 48 个写死的节点，用户无法贡献也无法带走。
需要一个最小、可移植、幂等的包格式，让内容能像文件一样复制。

## What Changes

- 定义 `shuaxue-pack` v1 格式（纯 JSON）：`kind=persona` 或 `kind=topic`。
- 新增接口：
  - `GET /api/packs`：格式信息 + 当前库存统计
  - `GET /api/packs/export?kind=persona|topic`：导出当前人格 / 公开知识与卡片
  - `POST /api/packs/import`：导入，幂等，仅本机或真实管理令牌
- 导出永不包含：Key、用户、私人教材卡片。
- 导入写入：人格（按 key 去重）、知识节点（按 slug）、关系、卡片（按标题+领域）、来源（标记 unverified）。
- 前端 `/packs` 页面：导出下载、选文件/粘贴导入、覆盖开关、格式示例、导入结果统计。
- 文档 `docs/PACK-FORMAT.md` 作为对外规范。

## Capabilities

### New Capabilities
- `content-packs`：包格式、导出、幂等导入、来源可追溯、隐私边界。

### Modified Capabilities
无。

## Impact

- 后端：`app/services/packs.py`、`app/routers/packs.py`、`app/main.py`、`tests/test_packs.py`。
- 前端：`app/packs/page.tsx`、`app-shell.tsx` 导航与 guest 入口。
- 无数据库迁移（复用现有 `AIPersona` / `KnowledgeNode` / `KnowledgeEdge` / `Post` / `PostSource`）。
