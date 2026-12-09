# ai-providers Specification

## Purpose

把模型调用做成可插拔 Provider（OpenAI 兼容 / Anthropic / Ollama / 离线），支持多 Provider 管理与模型切换，并把密钥、超时、错误处理都收在服务端。

## Requirements

### Requirement: Provider 抽象
系统必须（MUST）把模型调用抽象为可插拔 Provider，至少实现 `openai`（OpenAI 兼容）、`anthropic`、`ollama` 三种类型，并保留 `offline` 兜底。新增供应商不得要求修改核心调用代码。

#### Scenario: 按类型构建
- **WHEN** 本机配置里存在 Provider 条目
- **THEN** 系统按 `kind` 构建对应实现
- **AND** 未知 `kind` 返回离线实现并给出说明

#### Scenario: 协议差异
- **WHEN** Provider 类型为 `anthropic`
- **THEN** 请求发往 `/v1/messages`，使用 `x-api-key` 与 `anthropic-version`
- **AND** 不发送 OpenAI 的 `response_format`、`Authorization: Bearer`

#### Scenario: Ollama 无 Key
- **WHEN** Provider 类型为 `ollama` 且没有填写 Key
- **THEN** 仍可调用 `/api/chat`
- **AND** 存在 Key 时作为 Bearer 发送（反向代理场景）

### Requirement: 多 Provider 管理
系统必须（MUST）支持多个 Provider 并存、编辑、删除，并恰好有一个「当前 Provider」。

#### Scenario: 新增
- **WHEN** 用户新增 Provider
- **THEN** 写入本机配置并返回掩码后的列表
- **AND** 可选择是否立即设为当前

#### Scenario: 删除当前 Provider
- **WHEN** 用户删除当前 Provider 且仍有其他 Provider
- **THEN** 自动把剩余第一个设为当前
- **AND** 删除最后一个后回到离线模式

#### Scenario: 编辑
- **WHEN** 用户只改模型或名称
- **THEN** 已保存的 Key 保留
- **AND** 不要求重新输入

### Requirement: 连接测试
系统必须（MUST）为每个 Provider 提供连接测试，最多发起一次最小请求。

#### Scenario: 成功
- **WHEN** 连接测试成功
- **THEN** 返回延迟、模型回包片段
- **AND** 不记录、不回显 Key

#### Scenario: 失败
- **WHEN** Key 无效、超时、网络不通或模型不存在
- **THEN** 返回归一化错误类型与脱敏后的说明
- **AND** 不抛 500，不影响其他 Provider

### Requirement: 超时与错误归一化
系统必须（MUST）允许每个 Provider 设置请求超时，并统一把失败归类为可读类型。

#### Scenario: 超时
- **WHEN** 上游在超时时间内没有响应
- **THEN** 错误类型为 `timeout`
- **AND** 生成流程降级到离线内容而非整站报错

#### Scenario: 错误分类
- **WHEN** 上游返回 401/403、429、404、400/422、5xx
- **THEN** 分别归类为 `auth`、`rate_limit`、`model_not_found`、`bad_request`、`server`

### Requirement: 模型切换
系统必须（MUST）支持在当前 Provider 上切换模型，并支持拉取模型列表（上游支持时）。

#### Scenario: 切换
- **WHEN** 用户提交新的模型名并设为当前
- **THEN** 立即生效，无需重启后端

#### Scenario: 列模型
- **WHEN** 上游提供 `/models` 或 `/api/tags`
- **THEN** 返回可选模型列表
- **AND** 上游不支持时返回空列表与说明

### Requirement: 密钥只在服务端
所有 Provider 密钥必须（MUST）只保存在服务端本机文件，不得出现在客户端可见的任何响应、错误、日志或构建产物中。

#### Scenario: 读取配置
- **WHEN** 客户端读取 Provider 列表
- **THEN** 只得到 `key_set` 与末尾 4 位
- **AND** 响应体不含明文 Key

#### Scenario: 上游回显 Key
- **WHEN** 上游错误信息里带着提交的 Key
- **THEN** 返回与写入日志前替换为 `[REDACTED]`

#### Scenario: 校验失败
- **WHEN** 请求体校验失败（422）
- **THEN** 出错详情不含提交的字段值

### Requirement: 合规接入
系统必须（MUST）只通过供应商官方 API 接入，不得抓取网页登录 Cookie、Session Token，也不得绕过供应商订阅限制。

#### Scenario: 接入方式
- **WHEN** 用户配置 Provider
- **THEN** 只接受 API Base URL 与 API Key
- **AND** 不存在导入浏览器 Cookie/登录态的功能

#### Scenario: Base URL 限制
- **WHEN** 提交非 http(s)、带用户名密码、或指向云元数据/链路本地地址的 Base URL
- **THEN** 拒绝保存并返回说明
