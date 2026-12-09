# Tasks: 本机自带 Key（BYO）

- [x] 1.1 `local_settings` 读写本机 JSON，Key 不回显
- [x] 1.2 `resolve_provider` 本机配置优先；不完整则离线
- [x] 1.3 `ai.probe()` 一次最小请求自测
- [x] 1.4 `/api/setup/ai` GET/PUT/DELETE + `/api/setup/ai/test`
- [x] 1.5 设置接口仅回环地址；远程需 `X-Admin-Token`
- [x] 1.6 `/api/ai/status` 增加 `source` / `key_hint`
- [x] 2.1 `/setup` 页面：选供应商、粘贴 Key、模型、保存并测试、清除
- [x] 2.2 全局离线横幅 + 「导入我的 Key」入口
- [x] 2.3 侧边栏加入「导入 AI Key」；guest 也能打开设置页
- [x] 3.1 `tests/test_local_setup.py` 16 条
- [x] 3.2 后端 94 tests 通过；typecheck + build 通过
- [x] 3.3 浏览器闭环：保存→测试(401)→清除→离线横幅
- [x] 3.4 清空仓库内所有第三方 Key，审计写入 `docs/SECURITY-CHECK.md`
