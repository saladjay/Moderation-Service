# Moderation Service

可扩展的内容审核服务，支持向量检索和多维度审核。通过复用历史审核结果，显著降低第三方 API 调用成本，同时保持高准确率。

## 特性

- 🔌 **可插拔架构**：支持多维度审核插件（亲密度、安全性等）
- 🚀 **向量检索优化**：复用历史审核结果，降低 API 调用成本
- 📦 **双模式部署**：支持库模式和服务模式
- 🔄 **版本化管理**：用户画像和 Embedding 版本化，平滑升级
- 💾 **智能缓存**：Redis 缓存第三方 API 调用结果
- 🎯 **依赖注入**：灵活的第三方适配器接口
- 📊 **可观测性**：完整的日志和指标收集

## 目录

- [快速开始](#快速开始)
- [库模式使用](#库模式使用)
- [服务模式使用](#服务模式使用)
- [配置说明](#配置说明)
- [开发指南](#开发指南)
- [架构设计](#架构设计)

## 快速开始

### 安装

使用 `uv` 进行包管理（推荐）：

```bash
# 安装 uv（如果尚未安装）
# macOS/Linux: curl -LsSf https://astral.sh/uv/install.sh | sh
# Windows: powershell -c "irm https://astral.sh/uv/install.ps1 | iex"

# 克隆项目
git clone <repository-url>
cd moderation-service

# 同步依赖
uv sync
```

或使用传统 pip：

```bash
pip install -e .
```

### 环境准备

1. **配置环境变量**

```bash
cp .env.example .env
```

编辑 `.env` 文件：

```env
# 数据库配置
DATABASE_URL=postgresql://user:password@localhost:5432/moderation

# Redis 配置
REDIS_URL=redis://localhost:6379/0

# Qdrant 配置
QDRANT_URL=http://localhost:6333
QDRANT_COLLECTION=intimacy_emb_v2025_01

# Embedding 配置
EMBEDDING_MODEL=text-embedding-3-large
EMBEDDING_VERSION=v2025_01

# 第三方 API（可选）
OPENAI_API_KEY=your-api-key-here
```

2. **启动依赖服务**

使用 Docker Compose（推荐）：

```bash
docker-compose up -d
```

或手动启动：

```bash
# PostgreSQL
docker run -d -p 5432:5432 -e POSTGRES_PASSWORD=password postgres:15

# Redis
docker run -d -p 6379:6379 redis:7

# Qdrant
docker run -d -p 6333:6333 qdrant/qdrant
```

## 库模式使用

库模式适合将审核服务集成到现有应用中，提供最大的灵活性和性能。

### 基础使用

```python
import asyncio
from moderation_service.core.service import ModerationService
from moderation_service.infrastructure.vector_store import QdrantVectorStore
from moderation_service.infrastructure.cache import CacheLayer
from moderation_service.infrastructure.database import DatabaseManager

async def main():
    # 初始化基础设施
    vector_store = QdrantVectorStore(
        url="http://localhost:6333",
        collection_name="intimacy_emb_v2025_01"
    )
    cache = CacheLayer(redis_url="redis://localhost:6379/0")
    db = DatabaseManager(database_url="postgresql://user:password@localhost:5432/moderation")
    
    # 初始化审核服务
    service = ModerationService(
        vector_store=vector_store,
        cache=cache,
        database=db
    )
    
    # 执行审核
    result = await service.check(
        text="你好，很高兴认识你",
        dimensions=["intimacy"],
        context={
            "profile": {
                "age": 25,
                "gender": "female",
                "persona": "温柔体贴的女友",
                "intimacy_stage": 1,
                "profile_version": "v1.0"
            }
        },
        policy="default"
    )
    
    print(f"决策: {result['decision']['final']}")
    print(f"亲密度评分: {result['results']['intimacy']['score']}")
    print(f"来源: {result['results']['intimacy']['extra']['source']}")

if __name__ == "__main__":
    asyncio.run(main())
```

### 自定义第三方适配器

```python
from moderation_service.api.adapters import ThirdPartyAdapter
from typing import Dict, Any

class MyCustomAdapter(ThirdPartyAdapter):
    """自定义第三方平台适配器"""
    
    def __init__(self, api_client):
        self.api_client = api_client
    
    async def get_intimacy_score(
        self, 
        text: str, 
        context: Dict[str, Any]
    ) -> float:
        """调用自己的 API 获取亲密度评分"""
        response = await self.api_client.analyze(
            text=text,
            user_profile=context.get("profile", {})
        )
        return response.intimacy_score

# 使用自定义适配器
from moderation_service.plugins.intimacy import IntimacyChecker

adapter = MyCustomAdapter(my_api_client)
intimacy_checker = IntimacyChecker(
    threshold=0.6,
    vector_store=vector_store,
    cache=cache,
    third_party_adapter=adapter
)

service = ModerationService(
    vector_store=vector_store,
    cache=cache,
    database=db,
    custom_plugins={"intimacy": intimacy_checker}
)
```

### 批量审核

```python
async def batch_moderate(texts: list, profile: dict):
    """批量审核多条文本"""
    tasks = [
        service.check(
            text=text,
            dimensions=["intimacy"],
            context={"profile": profile}
        )
        for text in texts
    ]
    results = await asyncio.gather(*tasks)
    return results

# 使用
texts = [
    "你好，很高兴认识你",
    "我想和你一起去看电影",
    "我爱你"
]
results = await batch_moderate(texts, profile)
```

## 服务模式使用

服务模式适合微服务架构，多个服务共享审核能力。

### 启动服务

```bash
# 开发模式（自动重载）
uv run python run_api_server.py

# 或使用 uvicorn
uv run uvicorn moderation_service.api.app:app --host 0.0.0.0 --port 8000 --reload

# 生产模式
uv run uvicorn moderation_service.api.app:app --host 0.0.0.0 --port 8000 --workers 4
```

### API 调用示例

**Python 客户端**

```python
import httpx

async def check_content(text: str, profile: dict):
    async with httpx.AsyncClient() as client:
        response = await client.post(
            "http://localhost:8000/moderation/check",
            json={
                "text": text,
                "dimensions": ["intimacy"],
                "context": {
                    "profile": profile
                },
                "policy": "default"
            }
        )
        return response.json()

# 使用
result = await check_content(
    text="你好，很高兴认识你",
    profile={
        "age": 25,
        "gender": "female",
        "persona": "温柔体贴的女友",
        "intimacy_stage": 1,
        "profile_version": "v1.0"
    }
)
```

**cURL**

```bash
curl -X POST "http://localhost:8000/moderation/check" \
  -H "Content-Type: application/json" \
  -d '{
    "text": "你好，很高兴认识你",
    "dimensions": ["intimacy"],
    "context": {
      "profile": {
        "age": 25,
        "gender": "female",
        "persona": "温柔体贴的女友",
        "intimacy_stage": 1,
        "profile_version": "v1.0"
      }
    },
    "policy": "default"
  }'
```

**JavaScript/TypeScript**

```typescript
async function checkContent(text: string, profile: any) {
  const response = await fetch('http://localhost:8000/moderation/check', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      text,
      dimensions: ['intimacy'],
      context: { profile },
      policy: 'default'
    })
  });
  return response.json();
}
```

### API 文档

启动服务后，访问以下地址查看自动生成的 API 文档：

- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## 配置说明

Moderation Service 支持通过环境变量和配置文件进行配置。详细配置指南请参考 [Configuration Guide](docs/configuration.md)。

### 快速配置

1. **复制环境变量示例文件**

```bash
cp .env.example .env
# 编辑 .env 文件，填入实际配置
```

2. **（可选）使用配置文件**

```bash
# 复制配置文件示例
cp config.example.yaml config.yaml
# 编辑 config.yaml，自定义插件和策略配置
```

### 环境变量

所有环境变量需要添加 `MODERATION_` 前缀。

| 变量名 | 说明 | 默认值 | 必需 |
|--------|------|--------|------|
| `MODERATION_DATABASE_URL` | PostgreSQL 连接字符串 | - | 是 |
| `MODERATION_REDIS_URL` | Redis 连接字符串 | `redis://localhost:6379/0` | 否 |
| `MODERATION_QDRANT_URL` | Qdrant 服务地址 | `http://localhost:6333` | 否 |
| `MODERATION_QDRANT_COLLECTION_NAME` | Qdrant 集合名称 | `intimacy_samples` | 否 |
| `MODERATION_EMBEDDING_MODEL` | Embedding 模型名称 | `text-embedding-3-large` | 是 |
| `MODERATION_EMBEDDING_VERSION` | Embedding 版本标识 | `v2025_01` | 是 |
| `MODERATION_OPENAI_API_KEY` | OpenAI API 密钥（可选） | - | 否 |
| `MODERATION_CACHE_TTL` | 缓存过期时间（秒） | `604800` (7天) | 否 |
| `MODERATION_LOG_LEVEL` | 日志级别 | `INFO` | 否 |
| `MODERATION_CONFIG_FILE` | 配置文件路径（可选） | - | 否 |

### 配置文件

支持 YAML 和 JSON 格式的配置文件，用于配置插件和策略。

**config.yaml 示例**：

```yaml
plugins:
  intimacy:
    enabled: true
    threshold: 0.6
    retrieval_threshold: 0.95
    use_vector_store: true
    use_cache: true
    use_third_party: false

policies:
  default:
    name: default
    description: "Balanced policy for general use"
    priority_order:
      - reject
      - rewrite
      - warn
      - pass

default_policy: default
default_dimensions:
  - intimacy
```

### 配置优先级

配置加载优先级（从高到低）：

1. **环境变量** - 最高优先级
2. **配置文件** (YAML/JSON)
3. **默认值** - 最低优先级

### 审核策略配置

策略定义了如何根据审核结果做出最终决策。可通过配置文件自定义策略：

**内置策略**：

- **default**: 平衡策略，适用于一般场景
- **strict**: 严格策略，适用于敏感内容
- **permissive**: 宽松策略，适用于休闲内容

**自定义策略示例**：

```yaml
policies:
  custom:
    name: custom
    description: "Custom policy for specific use case"
    priority_order:
      - reject    # 最高优先级
      - warn
      - pass
      - rewrite   # 最低优先级
```

### 插件配置

可通过配置文件启用/禁用特定审核插件：

```yaml
plugins:
  intimacy:
    enabled: false  # 禁用亲密度审核
```

详细配置说明请参考 [Configuration Guide](docs/configuration.md)。

## 开发指南

### 代码质量检查

```bash
# 格式化代码
uv run ruff format .

# 代码检查
uv run ruff check .

# 类型检查
uv run mypy moderation_service
```

### 运行测试

```bash
# 运行所有测试
uv run pytest

# 运行单元测试
uv run pytest tests/unit

# 运行属性测试
uv run pytest tests/property

# 运行集成测试
uv run pytest tests/integration

# 生成覆盖率报告
uv run pytest --cov=moderation_service --cov-report=html
```

### 实现自定义插件

参见 [开发者指南](docs/DEVELOPER_GUIDE.md) 了解如何：

- 实现自定义审核插件
- 实现自定义第三方适配器
- 扩展新的审核维度

## 项目结构

```
moderation-service/
├── moderation_service/          # 主包
│   ├── core/                    # 核心模块
│   │   ├── service.py          # ModerationService 主类
│   │   ├── pipeline.py         # 管道执行器
│   │   ├── policy.py           # 策略引擎
│   │   ├── router.py           # 维度路由器
│   │   └── profile.py          # 用户画像管理
│   ├── plugins/                 # 审核插件
│   │   ├── base.py             # 插件基类
│   │   └── intimacy.py         # 亲密度审核插件
│   ├── infrastructure/          # 基础设施
│   │   ├── vector_store.py     # 向量存储
│   │   ├── cache.py            # 缓存层
│   │   ├── database.py         # 数据库访问
│   │   └── migrations.py       # 数据库迁移
│   ├── api/                     # API 层
│   │   ├── app.py              # FastAPI 应用
│   │   ├── routes.py           # 路由定义
│   │   ├── models.py           # 请求/响应模型
│   │   └── adapters.py         # 第三方适配器
│   └── utils/                   # 工具模块
│       ├── config.py           # 配置管理
│       ├── logger.py           # 日志工具
│       ├── metrics.py          # 指标收集
│       └── error_handling.py   # 错误处理
├── tests/                       # 测试
│   ├── unit/                   # 单元测试
│   ├── integration/            # 集成测试
│   └── property/               # 属性测试
├── examples/                    # 示例代码
├── docs/                        # 文档
├── pyproject.toml              # 项目配置
└── README.md                   # 项目文档
```

## 架构设计

### 核心概念

1. **检索增强审核（RAG for Moderation）**：优先从历史样本中检索相似案例，只在必要时调用审核模型
2. **语义连续性**：通过联合 embedding（文本 + 用户画像）确保检索的语义相关性
3. **版本化演进**：用户画像 Schema 和 Embedding 模型均支持版本化
4. **自举学习循环**：每次第三方调用的结果都会反哺向量库，系统越用越准、越用越便宜

### 工作流程

```
1. 接收审核请求（文本 + 用户画像）
   ↓
2. 生成联合 Embedding（文本 + 画像摘要）
   ↓
3. 向量检索历史样本
   ↓
4. 相似度 >= 阈值？
   ├─ 是 → 直接返回历史结果
   └─ 否 → 继续
       ↓
5. 检查缓存（第三方 API 结果）
   ↓
6. 缓存命中？
   ├─ 是 → 返回缓存结果
   └─ 否 → 继续
       ↓
7. 执行审核（规则 + 模型 + 第三方）
   ↓
8. 存储结果（向量库 + 数据库 + 缓存）
   ↓
9. 返回审核结果
```

详见 [设计文档](.kiro/specs/moderation-service/design.md)

## 性能优化

### 向量检索优化

- 使用 ANN（近似最近邻）算法，检索延迟 < 50ms
- 二次过滤确保用户画像关键字段匹配
- 支持批量检索

### 缓存策略

- Redis 缓存第三方 API 调用结果
- 默认 TTL 7 天
- 缓存键基于文本和模型版本

### 成本节约

通过向量检索和缓存，可以减少 70-90% 的第三方 API 调用：

- 向量检索命中率：60-80%
- 缓存命中率：10-20%
- 实际 API 调用：10-30%

## 监控与可观测性

### 日志

结构化日志记录所有审核请求：

```python
{
  "timestamp": "2025-01-20T10:30:00Z",
  "request_id": "uuid",
  "text": "...",
  "profile_version": "v1.0",
  "decision": "pass",
  "source": "retrieval",
  "similarity": 0.97,
  "latency_ms": 45
}
```

### 指标

关键指标：

- `moderation_requests_total`: 总请求数
- `vector_retrieval_hit_rate`: 向量检索命中率
- `cache_hit_rate`: 缓存命中率
- `third_party_api_calls`: 第三方 API 调用次数
- `moderation_latency_seconds`: 审核延迟

## 常见问题

### Q: 如何切换 Embedding 版本？

A: 修改环境变量 `EMBEDDING_VERSION`，系统会自动使用新版本的向量集合。建议先双写一段时间，确保新库有足够样本后再切换。

### Q: 向量库不可用时会怎样？

A: 系统会自动降级，跳过向量检索，直接使用规则引擎或第三方 API 进行审核。

### Q: 如何添加新的审核维度？

A: 实现 `ModerationPlugin` 接口，注册到 `PLUGIN_REGISTRY`。详见[开发者指南](docs/DEVELOPER_GUIDE.md)。

### Q: 支持哪些 Embedding 模型？

A: 支持任何返回向量的模型，推荐使用 OpenAI text-embedding-3-large 或 text-embedding-3-small。

## 贡献

欢迎贡献代码、报告问题或提出建议！

## 许可证

MIT

## 相关文档

- [设计文档](.kiro/specs/moderation-service/design.md)
- [需求文档](.kiro/specs/moderation-service/requirements.md)
- [开发者指南](docs/DEVELOPER_GUIDE.md)
- [API 文档](docs/API.md)
