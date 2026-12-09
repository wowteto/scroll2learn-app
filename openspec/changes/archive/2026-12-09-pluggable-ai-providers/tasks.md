# Tasks: 可插拔 AI Provider

- [x] 1.1 `app/providers/base.py`：BaseProvider、ProviderError、错误分类、Key 脱敏
- [x] 1.2 `openai_compat.py`：chat/stream/probe、json_mode 回退、gpt-oss 与 Cloudflare 参数
- [x] 1.3 `anthropic.py`：/v1/messages、system 提取、SSE 解析、错误映射
- [x] 1.4 `ollama.py`：/api/chat、NDJSON 流、/api/tags 模型检查
- [x] 1.5 `offline.py` + `registry.py`：优先级、损坏配置离线、env 兼容
- [x] 2.1 `local_config.json` v2：多 Provider、迁移、原子写入、Base URL 校验
- [x] 2.2 `/api/providers`：列表/新增/修改/删除/启用/切换模型/测试/模型列表
- [x] 2.3 `deps.require_local_owner`：占位令牌拒绝、常量时间比较；测试接口 CSRF 头
- [x] 2.4 `services/ai.py` 委托到 Provider；恢复 `offline_result`；`/api/ai/status` 去掉 key_hint
- [x] 3.1 `/setup` 重写：多 Provider 卡片、新增表单、测试、设为当前、切换模型、删除
- [x] 3.2 登录页增加「导入 AI Key」入口
- [x] 4.1 `tests/test_providers.py`（MockTransport）
- [x] 4.2 `tests/test_providers_api.py`（管理 + 安全）
- [x] 4.3 全量 pytest：109 passed
- [x] 4.4 typecheck + build
- [x] 4.5 浏览器闭环：新增 → 测试失败 → 切换模型 → 删除 → 离线
- [x] 5.1 README / 规格 / 归档
