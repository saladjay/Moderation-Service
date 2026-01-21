# 数据库模块实现文档

## 概述

数据库模块提供了 PostgreSQL 数据持久化能力，用于存储审核样本的元数据。该模块支持同步和异步两种操作模式，并提供了完整的 CRUD 接口。

## 核心组件

### 1. IntimacySample 模型

数据库表模型，定义了亲密度审核样本的完整结构：

```python
class IntimacySample(Base):
    """亲密度审核样本表"""
    
    # 主键
    id: UUID
    
    # 输入
    text: str                    # 待审核文本
    profile_version: str         # 用户画像版本
    raw_profile: dict            # 原始用户画像 JSON
    profile_summary: str         # 用户画像自然语言摘要
    
    # 输出
    intimacy_score: float        # 亲密度评分 0-1
    label: str                   # 审核标签: pass/warn/rewrite/reject
    confidence: float            # 结果置信度
    
    # 元数据
    embedding_model: str         # Embedding 模型名称
    embedding_version: str       # Embedding 版本
    model_provider: str          # 模型提供商
    model_version: str           # 模型版本
    source: str                  # 结果来源: retrieval/third_party/local_model/rule
    
    # 时间戳
    created_at: datetime         # 创建时间
```

### 2. DatabaseManager

数据库管理器，负责数据库连接和表管理：

```python
# 同步模式
db_manager = DatabaseManager("postgresql://user:pass@localhost/db", async_mode=False)
db_manager.create_tables_sync()

# 异步模式
db_manager = DatabaseManager("postgresql://user:pass@localhost/db", async_mode=True)
await db_manager.create_tables()
```

### 3. SampleRepository

样本数据访问层，提供 CRUD 操作：

```python
repository = SampleRepository(db_manager)

# 插入样本
sample_id = repository.insert_sample_sync(
    text="你好",
    profile_version="v2.0",
    raw_profile={"age": 25},
    profile_summary="年龄:25",
    intimacy_score=0.65,
    label="pass",
    embedding_model="text-embedding-3-large",
    embedding_version="v2025_01",
    source="third_party"
)

# 查询样本
sample = repository.get_sample_by_id_sync(sample_id)

# 列表查询
samples = repository.query_samples_sync(
    embedding_version="v2025_01",
    label="pass",
    limit=10
)

# 统计数量
count = repository.count_samples_sync(label="pass")
```

## 数据库表结构

### intimacy_samples 表

| 字段名 | 类型 | 说明 | 索引 |
|--------|------|------|------|
| id | UUID | 主键 | PRIMARY KEY |
| text | TEXT | 待审核文本 | - |
| profile_version | VARCHAR(16) | 用户画像版本 | INDEX |
| raw_profile | JSONB | 原始用户画像 | - |
| profile_summary | TEXT | 用户画像摘要 | - |
| intimacy_score | FLOAT | 亲密度评分 | - |
| label | VARCHAR(16) | 审核标签 | INDEX |
| confidence | FLOAT | 置信度 | - |
| embedding_model | VARCHAR(64) | Embedding 模型 | - |
| embedding_version | VARCHAR(32) | Embedding 版本 | INDEX |
| model_provider | VARCHAR(32) | 模型提供商 | - |
| model_version | VARCHAR(64) | 模型版本 | - |
| source | VARCHAR(32) | 结果来源 | INDEX |
| created_at | TIMESTAMP | 创建时间 | INDEX |

### 索引说明

- `idx_profile_version`: 按用户画像版本查询
- `idx_embedding_version`: 按 Embedding 版本查询
- `idx_created_at`: 按时间排序和范围查询
- `idx_label`: 按审核标签过滤
- `idx_source`: 按结果来源统计

## 使用指南

### 1. 初始化数据库

使用迁移脚本创建表：

```bash
# 创建表
python -m moderation_service.infrastructure.migrations create

# 删除表（谨慎使用）
python -m moderation_service.infrastructure.migrations drop
```

或在代码中手动创建：

```python
from moderation_service.infrastructure.database import DatabaseManager
from moderation_service.utils.config import settings

db_manager = DatabaseManager(settings.database_url, async_mode=False)
db_manager.create_tables_sync()
```

### 2. 插入样本

```python
from moderation_service.infrastructure.database import DatabaseManager, SampleRepository

db_manager = DatabaseManager(settings.database_url, async_mode=False)
repository = SampleRepository(db_manager)

sample_id = repository.insert_sample_sync(
    text="你好，很高兴认识你",
    profile_version="v2.0",
    raw_profile={
        "age": 25,
        "gender": "female",
        "intimacy_stage": 2
    },
    profile_summary="年龄:25\n性别:female\n亲密阶段:2",
    intimacy_score=0.65,
    label="pass",
    embedding_model="text-embedding-3-large",
    embedding_version="v2025_01",
    source="third_party",
    confidence=0.95,
    model_provider="openai",
    model_version="gpt-4"
)
```

### 3. 查询样本

```python
# 根据 ID 查询
sample = repository.get_sample_by_id_sync(sample_id)
print(f"文本: {sample['text']}")
print(f"评分: {sample['intimacy_score']}")

# 列表查询
samples = repository.query_samples_sync(
    embedding_version="v2025_01",
    profile_version="v2.0",
    label="pass",
    limit=10,
    offset=0
)

# 统计数量
total = repository.count_samples_sync()
pass_count = repository.count_samples_sync(label="pass")
```

### 4. 异步操作

```python
# 异步模式
db_manager = DatabaseManager(settings.database_url, async_mode=True)
repository = SampleRepository(db_manager)

# 异步插入
sample_id = await repository.insert_sample(
    text="测试",
    profile_version="v2.0",
    raw_profile={},
    profile_summary="",
    intimacy_score=0.5,
    label="pass",
    embedding_model="test",
    embedding_version="v1",
    source="rule"
)

# 异步查询
sample = await repository.get_sample_by_id(sample_id)
samples = await repository.query_samples(limit=10)
count = await repository.count_samples()
```

## 配置

在 `.env` 文件中配置数据库连接：

```env
DATABASE_URL=postgresql://user:password@localhost:5432/moderation
```

或在代码中使用 Settings：

```python
from moderation_service.utils.config import settings

print(settings.database_url)
```

## 数据迁移

### 创建表

```bash
python -m moderation_service.infrastructure.migrations create
```

### 删除表

```bash
python -m moderation_service.infrastructure.migrations drop
```

## 最佳实践

### 1. 使用上下文管理器

```python
# 同步模式
with db_manager.get_session() as session:
    # 执行数据库操作
    pass

# 异步模式
async with db_manager.get_async_session() as session:
    # 执行数据库操作
    pass
```

### 2. 批量插入

```python
# 批量插入多个样本
for text in texts:
    repository.insert_sample_sync(
        text=text,
        # ... 其他参数
    )
```

### 3. 分页查询

```python
page_size = 20
page = 0

while True:
    samples = repository.query_samples_sync(
        limit=page_size,
        offset=page * page_size
    )
    
    if not samples:
        break
    
    # 处理样本
    for sample in samples:
        print(sample['text'])
    
    page += 1
```

### 4. 条件过滤

```python
# 多条件组合查询
samples = repository.query_samples_sync(
    embedding_version="v2025_01",
    profile_version="v2.0",
    label="pass",
    source="third_party",
    limit=100
)
```

## 性能优化

### 1. 索引使用

表已经创建了以下索引：
- `profile_version`: 用于按版本过滤
- `embedding_version`: 用于按 Embedding 版本过滤
- `created_at`: 用于时间范围查询和排序
- `label`: 用于按标签过滤
- `source`: 用于按来源统计

### 2. 连接池

SQLAlchemy 自动管理连接池，默认配置：
- `pool_pre_ping=True`: 自动检测失效连接
- 连接池大小可通过 URL 参数配置

### 3. 批量操作

对于大量数据插入，考虑使用批量插入：

```python
from sqlalchemy import insert

samples = [
    {
        "text": f"文本 {i}",
        "profile_version": "v2.0",
        # ... 其他字段
    }
    for i in range(1000)
]

with db_manager.get_session() as session:
    session.execute(insert(IntimacySample), samples)
    session.commit()
```

## 故障排查

### 1. 连接失败

检查数据库 URL 配置：
```python
from moderation_service.utils.config import settings
print(settings.database_url)
```

### 2. 表不存在

运行迁移脚本创建表：
```bash
python -m moderation_service.infrastructure.migrations create
```

### 3. 权限问题

确保数据库用户有足够的权限：
```sql
GRANT ALL PRIVILEGES ON DATABASE moderation TO user;
```

## 示例代码

完整示例请参考：
- `examples/database_example.py`: 基本使用示例
- `tests/unit/test_database.py`: 单元测试示例

## 相关文档

- [需求文档](.kiro/specs/moderation-service/requirements.md)
- [设计文档](.kiro/specs/moderation-service/design.md)
- [任务列表](.kiro/specs/moderation-service/tasks.md)
