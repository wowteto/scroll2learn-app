# platform-ops Specification

## Purpose

让刷学在没有 Docker 的开发机上也能真实运行，同时提供 PostgreSQL 生产迁移、测试、容器化部署与可观测性路径。

## Requirements

### Requirement: 无 Docker 本地启动
项目必须（MUST）在本机只依赖 Node 与 Python 的情况下启动后端、前端与数据库（SQLite），并给出可复制命令。

#### Scenario: 本地启动
- **WHEN** 开发者按 README 执行后端与前端启动命令
- **THEN** API 在本地端口可用，前端可打开并完成匿名登录
- **AND** 首次启动自动建表并写入公共种子内容

#### Scenario: 无模型密钥
- **WHEN** 未配置任何 AI API Key
- **THEN** 应用仍可运行，AI 功能明确显示为离线引擎

### Requirement: 生产数据库迁移
必须（MUST）提供 Alembic 迁移，支持 PostgreSQL 与 pgvector，并在迁移中启用 Row Level Security。

#### Scenario: 执行迁移
- **WHEN** 在 PostgreSQL 上运行 `alembic upgrade head`
- **THEN** 创建所有表、索引、扩展与 RLS 策略
- **AND** 重复执行不会破坏已有数据

#### Scenario: 本地 SQLite
- **WHEN** 使用默认开发配置
- **THEN** 迁移或建表逻辑可回退到 SQLite 兼容路径
- **AND** 明确说明 SQLite 不提供 RLS

### Requirement: 健康检查
后端必须（MUST）提供健康检查接口，报告数据库与 AI 配置状态。

#### Scenario: 健康查询
- **WHEN** GET 健康接口
- **THEN** 返回服务状态、数据库连通性、AI provider 名称与是否离线模式

### Requirement: 自动化测试
必须（MUST）提供可执行的后端测试，覆盖认证、隔离、Feed 去重、评论树、测验与掌握度更新。

#### Scenario: 运行测试
- **WHEN** 执行 `pytest`
- **THEN** 测试使用独立临时数据库，退出码为 0
- **AND** 不依赖真实外部模型

### Requirement: 容器化部署
必须（MUST）提供 Docker Compose，包含 PostgreSQL、后端与前端，并说明生产环境变量与反向代理。

#### Scenario: 启动编排
- **WHEN** 执行 `docker compose up --build`
- **THEN** 三个服务启动，后端等待数据库健康后迁移并运行

### Requirement: 密钥不入前端
API Key、管理员密钥与数据库凭证必须（MUST）只从后端环境变量读取，不得出现在前端包或仓库中。

#### Scenario: 检查前端包
- **WHEN** 搜索前端产物
- **THEN** 不包含任何真实 API Key 或数据库凭证

### Requirement: 监控与备份
必须（MUST）提供结构化日志、AI 成本日报与数据库备份/恢复说明。

#### Scenario: 错误日志
- **WHEN** 后端发生异常
- **THEN** 输出包含请求路径、错误类型与请求 ID 的结构化日志
- **AND** 不记录用户隐私内容原文

#### Scenario: 备份
- **WHEN** 管理员按文档执行备份
- **THEN** 可导出数据库并验证恢复
