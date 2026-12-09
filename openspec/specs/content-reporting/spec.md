# content-reporting Specification

## Purpose

让用户能标记错误来源或可疑内容，形成人工反馈闭环，而不是让错误内容继续被推荐。用户报告只对管理员可见，多次报告会降低推荐权重并进入复核。

## Requirements

### Requirement: 用户报告内容问题
用户必须（MUST）能对帖子提交报错，至少包含原因与可选说明；报告只属于当前用户。

#### Scenario: 报告错误
- **WHEN** 用户点击「内容有误」并提交
- **THEN** 创建 private report（user_id, post_id, reason, detail）
- **AND** 返回成功，不公开给其他用户

#### Scenario: 重复报告
- **WHEN** 同一用户对同一帖子重复提交
- **THEN** 可新增记录或合并，但不得跨用户可见

### Requirement: 管理查看报告
管理员必须（MUST）能查看待处理报告与数量，用于人工复核来源。

#### Scenario: 管理员列表
- **WHEN** 管理员请求报告列表
- **THEN** 返回报告、原因、时间与帖子链接
- **AND** 普通用户被拒绝

### Requirement: 报告影响推荐
被多次报告的帖子必须（MUST）降低推荐权重或进入待复核状态，而不是继续正常推荐。

#### Scenario: 多次报告
- **WHEN** 某帖子报告数超过阈值
- **THEN** 推荐降权/待复核
- **AND** 不自动删除内容
