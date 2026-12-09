# Proposal: 官方包目录 + Apache-2.0

## Why

有了包格式还不够：新用户打开 `/packs` 看到的是一个空输入框，不知道「包长什么样、能干什么」。
需要一个**官方起步包目录**，点一下就能看到效果；同时仓库需要一个明确许可证，别人才能安心 fork、写包、提 PR。

## What Changes

- 仓库加入 `LICENSE`（Apache License 2.0），内容包默认 `CC-BY-4.0`（写在包内 `license` 字段）。
- 新增官方起步包（仓库内置、只读）：
  - `socratic-coach`：2 个苏格拉底式人格
  - `probability-101`：概率入门 3 节点 + 2 张卡
  - `computer-basics`：CPU/内存层级 2 节点 + 2 张卡
- 新增接口：
  - `GET /api/packs/catalog`：列出官方包元信息（名称、类型、作者、许可、数量）
  - `GET /api/packs/catalog/{id}`：返回完整包，供「一键导入」
- `/packs` 页面增加「官方包」卡片区，一键导入并显示统计。
- 官方包 id 严格校验（只允许字母数字 `-_`），未知 id 返回 404，目录内非法包会被跳过。

## Capabilities

### New Capabilities
无（扩展现有 `content-packs`）。

### Modified Capabilities
- `content-packs`：增加「官方包目录」与「一键导入」要求。

## Impact

- 后端：`app/services/packs.py`（catalog_items / catalog_pack）、`app/routers/packs.py`、
  `app/pack_catalog/*.json`、`tests/test_packs.py`。
- 前端：`app/packs/page.tsx` 官方包区。
- 仓库：`LICENSE`（Apache-2.0）、README 开源清单。
