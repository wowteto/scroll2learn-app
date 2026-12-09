# source-verification Specification

## Purpose

让每条参考来源都有可核查的健康状态，并明确「链接可访问」与「事实正确」不是同一件事，避免用假链接或空来源制造可信度假象。

## Requirements

### Requirement: 来源健康状态
系统必须（MUST）为每条帖子来源记录域名、核验状态、HTTP 状态码、核验时间与错误信息。

#### Scenario: 核验可访问链接
- **WHEN** 管理员触发来源核验，链接返回 2xx/3xx
- **THEN** 状态记为 `reachable`，保存状态码与时间
- **AND** 不把该状态宣传为「事实已证实」

#### Scenario: 链接打不开
- **WHEN** 链接超时、4xx/5xx 或 DNS 失败
- **THEN** 状态记为 `unreachable`，保存错误
- **AND** 帖子详情显示「打不开」

#### Scenario: 站点拦截自动核验
- **WHEN** 链接返回 401/403/429/451
- **THEN** 状态记为 `blocked`，显示「站点限制自动核验」
- **AND** 不误判为内容不存在

#### Scenario: 空链接
- **WHEN** 来源没有 URL（例如用户导入教材）
- **THEN** 状态记为 `unverified`，并标注「来自你的教材」
- **AND** 不生成假链接

### Requirement: 信任边界展示
帖子详情必须（MUST）显示来源核验状态，并固定展示「链接可访问 ≠ 事实正确」。

#### Scenario: 有来源
- **WHEN** 用户阅读帖子详情
- **THEN** 每条来源显示可访问/打不开/未核验
- **AND** 页面提示核验只代表链接健康

#### Scenario: 无来源
- **WHEN** 帖子没有任何来源
- **THEN** 显示「暂无可靠来源」警告
- **AND** 不显示为已验证

### Requirement: 管理核验
管理员必须（MUST）能一键核验全部或单篇来源，并得到真实成功/失败计数。

#### Scenario: 批量核验
- **WHEN** 管理员点击核验
- **THEN** 系统并发检查来源并返回 reachable/unreachable 数量
- **AND** 结果持久化，刷新后仍可见

### Requirement: 来源核验不是事实审查
系统必须（MUST）在文案与 API 中区分「链接健康」和「事实正确」，不得用 reachable 表示内容真实。

#### Scenario: 状态命名
- **WHEN** 返回来源状态
- **THEN** 使用 `reachable` / `unreachable` / `unverified`
- **AND** UI 文案不使用「已证实」
