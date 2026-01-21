# 项目结构

本文档描述了 Moderation Service 的项目结构和组织方式。

## 目录结构

```
moderation-service/
├── .kiro/                          # Kiro 规范文件
│   └── specs/
│       └── moderation-service/
│           ├── requirements.md     # 需求文档
│           ├── design.md          # 设计文档
│           └── tasks.md           # 任务列表
│
├── moderation_service/             # 主包
│   ├── __init__.py                # 包初始化，导出主要接口
│   │
│   ├── core/                      # 核心模块
│   │   ├── __init__.py
│   │   └── service.py             # ModerationService 主类
│   │
│   ├── plugins/                   # 审核插件
│   │   ├── __init__.py
│   │   └── base.py                # ModerationPlugin 抽象基类
│   │
│   ├── infrastructure/            # 基础设施层
│   │   └── __init__.py
│   │
│   ├── api/                       # API 层（FastAPI）
│   │   └── __init__.py
│   │
│   └── utils/                     # 工具模块
│       ├── __init__.py
│       ├── config.py              # 配置管理
│       └── logger.py              # 日志工具
│
├── tests/                         # 测试目录
│   ├── __init__.py
│   ├── unit/                      # 单元测试
│   │   ├── __init__.py
│   │   └── test_setup.py          # 基础设施测试
│   ├── integration/               # 集成测试
│   │   └── __init__.py
│   └── property/                  # 属性测试（PBT）
│       └── __init__.py
│
├── .env.example                   # 环境变量示例
├── .gitignore                     # Git 忽略文件
├── .python-version                # Python 版本（3.13）
├── Makefile                       # 开发任务快捷命令
├── pyproject.toml                 # 项目配置和依赖
├── README.md                      # 项目文档
├── STRUCTURE.md                   # 本文件
└── uv.lock                        # UV 依赖锁定文件
```

## 模块说明

### 核心模块 (core/)

包含服务的核心逻辑：

- **service.py**: `ModerationService` 主类，提供库模式的入口点
- 未来将添加：
  - `pipeline.py`: 管道执行器
  - `policy.py`: 策略引擎
  - `router.py`: 维度路由器

### 插件模块 (plugins/)

包含各种审核维度的插件实现：

- **base.py**: `ModerationPlugin` 抽象基类，定义插件接口
- 未来将添加：
  - `intimacy.py`: 亲密度审核插件
  - `safety.py`: 安全内容审核插件（未来）
  - `anthro.py`: 拟人度审核插件（未来）

### 基础设施模块 (infrastructure/)

包含外部依赖的封装：

- 未来将添加：
  - `vector_store.py`: 向量数据库接口和实现
  - `cache.py`: Redis 缓存层
  - `database.py`: PostgreSQL 数据库访问
  - `embedding.py`: Embedding 生成和管理

### API 模块 (api/)

FastAPI 服务模式接口：

- 未来将添加：
  - `main.py`: FastAPI 应用主文件
  - `routes.py`: API 路由定义
  - `models.py`: Pydantic 请求/响应模型

### 工具模块 (utils/)

通用工具和辅助函数：

- **config.py**: 配置管理，使用 Pydantic Settings
- **logger.py**: 日志工具，统一日志格式
- 未来将添加：
  - `profile.py`: 用户画像处理工具
  - `metrics.py`: 指标收集工具

## 开发工具配置

### pyproject.toml

包含以下配置：

- **项目元数据**: 名称、版本、描述、依赖等
- **Ruff 配置**: 代码格式化和 linting 规则
- **Mypy 配置**: 类型检查设置（strict 模式）
- **Pytest 配置**: 测试框架设置

### Makefile

提供常用开发命令的快捷方式：

- `make install`: 安装包
- `make install-dev`: 安装开发依赖
- `make format`: 格式化代码
- `make lint`: 代码检查
- `make type-check`: 类型检查
- `make test`: 运行所有测试
- `make coverage`: 生成覆盖率报告

所有命令都使用 `uv` 作为包管理器。

## 依赖管理

项目使用 `uv` 进行依赖管理：

### 核心依赖

- **FastAPI**: Web 框架（服务模式）
- **Pydantic**: 数据验证和配置管理
- **Redis**: 缓存层
- **Qdrant**: 向量数据库
- **PostgreSQL**: 元数据存储
- **SQLAlchemy**: ORM

### 开发依赖

- **Pytest**: 测试框架
- **Hypothesis**: 属性测试框架
- **Ruff**: 代码格式化和 linting
- **Mypy**: 静态类型检查
- **pytest-cov**: 测试覆盖率

## 代码质量标准

### 格式化

- 使用 Ruff 进行代码格式化
- 行长度限制：100 字符
- 使用现代 Python 类型注解（`list` 而非 `List`）

### 类型检查

- 启用 Mypy strict 模式
- 所有函数必须有类型注解
- 禁止未类型化的定义

### 测试

- 单元测试：测试单个组件的行为
- 集成测试：测试组件间的协作
- 属性测试：使用 Hypothesis 进行基于属性的测试
- 目标覆盖率：> 80%

## 下一步

根据任务列表 (tasks.md)，接下来将实现：

1. 核心接口定义（ModerationPlugin、VectorStore 等）
2. 用户画像管理模块
3. Embedding 管理模块
4. 向量存储实现
5. 缓存层实现
6. 亲密度审核插件
7. 策略引擎
8. 管道执行器
9. API 层

详见 `.kiro/specs/moderation-service/tasks.md`。
