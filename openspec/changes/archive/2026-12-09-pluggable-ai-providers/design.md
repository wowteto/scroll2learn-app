# Design: 可插拔 AI Provider

## Decisions

- **一个类一个协议**，共享 `BaseProvider` 的职责：超时、错误分类、错误脱敏、测试注入点。
  - `OpenAICompatProvider`：`POST {base}/chat/completions`；支持 `response_format`（不支持时自动去重重试）、
    SSE 流、gpt-oss 的 `reasoning_effort=low`、Cloudflare Qwen 的 `enable_thinking=false`。
  - `AnthropicProvider`：`POST {base}/v1/messages`；`x-api-key` + `anthropic-version: 2023-06-01`；
    system 消息单独提取、连续同角色合并；SSE 读取 `content_block_delta.text_delta`。
  - `OllamaProvider`：`POST {base}/api/chat`（`stream:false` 或 NDJSON 流），`format: json` 做结构化输出；
    `GET /api/tags` 列模型并先检查 `ollama pull` 是否缺失。
  - `OfflineProvider`：不发请求，`probe()` 直接说明离线原因。
- **多 Provider 存储**：`local_config.json` v2。每个条目独立 Key，切换当前 Provider 不会动别人的 Key，
  也就避免了「换供应商复用旧 Key」的问题。旧版结构在读取时迁移。
- **当前 Provider 解析顺序**：本机配置 > `.env`（开发者路径） > 离线。
  配置文件损坏时直接离线，不回退 `.env`。
- **原子写入**：临时文件 + `os.replace`，进程内 `threading.Lock`，避免半写坏文件。
- **Base URL 校验**：只允许 http/https，拒绝 userinfo、云元数据与链路本地地址；写入时和构建时都校验。
- **错误归一化**：`classify_status` 统一映射；`redact()` 把 Key 替换成 `[REDACTED]`，
  异常文本截 180 字符；`ai.chat` 捕获所有异常并返回失败结果，生成流程降级而不 500。
- **测试注入**：Provider 持有 `transport` 属性，测试用 `httpx.MockTransport` 断言请求体与响应解析，
  不访问真实网络。
- **权限**：`require_local_owner` 只信任回环地址；远程必须真实管理令牌（占位默认值一律 403）；
  无 body 的测试接口要求 `X-Requested-With: shuaxue`，强制 CORS 预检，避免 CSRF。

## Alternatives considered

- 把所有协议塞进 `ai.py` 的 if/else：改动一处供应商就要动核心文件，错误处理无法共享。放弃。
- 一个 Provider 一个配置文件：读写和迁移复杂；单文件 v2 更简单。
- 用 LangChain 等框架：多一层依赖与抽象，本地开源场景不值得。

## Risks

- **Anthropic 模型名**：不同账号可用模型不同，所以不设默认模型，要求用户填；连接测试会明确报 `model_not_found`。
- **Ollama 首次拉模型很慢**：测试只检查 `/api/tags`，缺模型时提示 `ollama pull`，不自动下载。
- **SSRF 残留**：允许私网/本机地址是为了 Ollama 与自建网关；文档说明只在本机使用，远程部署需额外出站策略。
- **多进程写入**：`threading.Lock` 只保证单进程；多 worker 部署需外部锁（未做，README 标注）。
- **Windows 权限**：`chmod 0o600` 在 Windows 上能力有限，靠本机使用 + gitignore 兜底。

## Testing

- `tests/test_providers.py`：三个协议的请求体、响应解析、流式分片、错误分类、Key 脱敏、probe 只发一次、注册表优先级与损坏配置。
- `tests/test_providers_api.py`：CRUD、启用/切换/删除回退、跨 Provider 不复用 Key、SSRF 拒绝、超时范围、CSRF 头、
  远程令牌（含占位令牌拒绝）、状态不含 key_hint、损坏配置离线。
- 浏览器：`/setup` 新增 Provider → 测试（network 失败）→ 切换模型 → 删除 → 回到离线。
