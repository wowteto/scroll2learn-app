# Tasks: 人格包 / 知识包

- [x] 1.1 `services/packs.py`：格式校验、导出、幂等导入、上限与字段校验
- [x] 1.2 persona：按 key 去重/覆盖；topic：节点、关系、卡片、来源
- [x] 1.3 导出只含公开内容，私卡不导出
- [x] 2.1 `/api/packs`（格式 + 统计）、`/api/packs/export`、`/api/packs/import`
- [x] 2.2 导入权限复用 `require_local_owner`
- [x] 3.1 `/packs` 页面：导出下载、选文件/粘贴、覆盖开关、示例、结果统计
- [x] 3.2 侧边栏「人格/知识包」入口；guest 可访问
- [x] 4.1 `tests/test_packs.py` 15 条
- [x] 4.2 全量 pytest 124 passed
- [x] 4.3 typecheck + build
- [x] 4.4 浏览器：示例导入（新增 1）→ 再导入（跳过 1）
- [x] 4.5 端到端：知识包导入 → Feed 中出现卡片（测试数据已清理）
- [x] 5.1 `docs/PACK-FORMAT.md` + README + 归档
