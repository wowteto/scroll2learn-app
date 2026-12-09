# legal-policies Specification

## Purpose

向用户清楚说明收集哪些数据、为什么收集、AI 内容边界、免费/付费与退款规则，并保留条款接受版本。法律页面未登录也可访问，正式上线前必须由专业人士审核。

## Requirements

### Requirement: 隐私通知
系统必须（MUST）提供未登录可访问的隐私说明，覆盖收集的数据、用途、AI 处理、保存与删除权利。

#### Scenario: 访客阅读
- **WHEN** 未登录用户打开 `/privacy`
- **THEN** 展示隐私说明，不要求登录
- **AND** 说明匿名 ID、邮箱、学习事件、刷动信号、教材、评论的用途

#### Scenario: AI 数据
- **WHEN** 隐私页说明 AI 处理
- **THEN** 明确哪些内容可能发送给模型供应商
- **AND** 不声称「绝不共享」而实际调用模型

### Requirement: 服务条款
系统必须（MUST）提供 `/terms`，说明可接受使用、AI 内容不保证完全正确、用户导入教材的权利责任。

#### Scenario: 条款页面
- **WHEN** 用户打开 `/terms`
- **THEN** 可阅读条款与 AI 免责声明
- **AND** 未登录也可访问

### Requirement: 退款条款
系统必须（MUST）提供 `/refund`，明确当前 MVP 免费、无自动扣费；如未来付费，说明退款规则与申请方式。

#### Scenario: 当前免费
- **WHEN** 用户阅读退款页
- **THEN** 明确「当前内测免费，不会扣费」
- **AND** 不展示不存在的支付按钮

#### Scenario: 未来付费
- **WHEN** 未来开通订阅
- **THEN** 页面说明 7 天未使用退款、已使用按比例等规则
- **AND** 标注正式上线前需法律审核

### Requirement: 条款接受记录
注册与升级必须（MUST）保存隐私/服务/退款条款的版本与接受时间。

#### Scenario: 注册记录
- **WHEN** 用户注册成功
- **THEN** `legal_acceptances` 保存三个条款版本与 ISO 时间
- **AND** 管理端可审计

### Requirement: 公开可访问
法律页面必须（MUST）在未登录状态可访问，不能被登录墙拦截。

#### Scenario: 游客
- **WHEN** 未登录用户直接打开法律页面
- **THEN** 页面正常显示
- **AND** 可返回登录页
