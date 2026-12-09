# topic-track Specification

## Purpose

让用户选定一个学习方向后，信息流与学习计划只围绕该方向推进，避免公共推荐把注意力拉回混合主题；用户随时可以解除锁定。

## Requirements

### Requirement: 持久化当前方向
用户选择主题后，系统必须（MUST）保存 `active_topic`，并在后续 Feed 请求中默认使用该方向。

#### Scenario: 选择计算机科学
- **WHEN** 用户点击「计算机科学」
- **THEN** 服务端保存 `active_topic=计算机科学`
- **AND** 下一次 Feed 未显式传主题时仍只返回计算机科学

#### Scenario: 刷新与重开
- **WHEN** 用户刷新页面或重新打开应用
- **THEN** 当前方向仍然生效
- **AND** UI 显示「当前方向：计算机科学」

### Requirement: 方向内推荐
锁定方向时，推荐必须（MUST）只在该主题内考虑难度、类型、兴趣与探索，不跨到其他领域。

#### Scenario: 不混入其他领域
- **WHEN** `active_topic=计算机科学`
- **THEN** Feed 所有帖子 `topic` 都是计算机科学
- **AND** 探索只在计算机科学内部变化

#### Scenario: 解除锁定
- **WHEN** 用户点击「全部」或清空方向
- **THEN** 恢复多主题推荐
- **AND** 旧方向不再作为默认过滤

### Requirement: 目标联动方向
用户设置学习目标并解析出领域后，系统必须（MUST）同步锁定该领域。

#### Scenario: 设置目标
- **WHEN** 用户输入「我想学习计算机科学」并成功解析
- **THEN** `active_topic` 设为计算机科学
- **AND** 学习计划节点只来自该领域

#### Scenario: 目标未覆盖
- **WHEN** 目标超出已覆盖领域
- **THEN** 不锁定不存在的领域
- **AND** 给出可选主题

### Requirement: 方向与搜索
搜索或主题筛选必须（MUST）尊重当前方向；显式选择其他主题时更新方向。

#### Scenario: 显式切换
- **WHEN** 用户在锁定计算机科学后点击「心理学」
- **THEN** 当前方向更新为心理学
- **AND** 后续 Feed 默认心理学

#### Scenario: 搜索
- **WHEN** 用户在当前方向内搜索
- **THEN** 只返回该方向内匹配内容
- **AND** 不因搜索结果混入其他领域
