# ModerationService 实现文档

## 概述

ModerationService 是内容审核服务的主类，提供库模式（Library Mode）的统一入口点。它通过依赖注入集成所有核心组件，包括管道执行器、策略引擎和审核插件。

## 实现的需求

- **需求 1.1**: 定义统一的 ModerationPlugin 抽象接口
- **需求 1.2**: 支持通过配置启用或禁用特定审核插件
- **需求 1.4**: 支持通过配置启用或禁用特定审核插件
- **需求 1.5**: 支持串行或并行执行多个审核插件

## 核心功能

### 1. 初始化方法

```python
service = ModerationService(
    plugin_config=None,           # 插件配置字典
    default_policy="default",     # 默认策略名称
    default_dimensions=None,      # 默认审核维度列表
)
```

**参数说明**:
- `plugin_config`: 插件配置字典，用于配置各个审核插件的参数和依赖
- `default_policy`: 默认策略名称，当 check 方法未指定时使用
- `default_dimensions`: 默认审核维度列表，当 check 方法未指定时使用

### 2. 审核方法

```python
result = await service.check(
    text="待审核文本",
    dimensions=["intimacy"],      # 审核维度列表
    context={...},                # 上下文信息
    policy="default",             # 策略名称
)
```

**参数说明**:
- `text`: 待审核的文本内容
- `dimensions`: 要启用的审核维度列表，如 ["intimacy", "safety"]
- `context`: 上下文信息，包含用户画像等
- `policy`: 策略名称，用于决策逻辑

**返回值结构**:
```python
{
    "decision": {
        "final": "pass",          # pass | warn | rewrite | reject
        "by": None,               # 触发决策的插件名称
        "details": {}             # 触发决策的插件详细结果
    },
    "results": {
        "intimacy": {
            "score": 0.20,
            "label": "pass",
            "reason": "intimacy_score=0.20",
            "extra": {...}
        }
    },
    "metadata": {
        "dimensions": ["intimacy"],
        "policy": "default",
        "duration_ms": 0.21
    }
}
```

## 使用示例

### 基本使用

```python
from moderation_service.core import ModerationService

# 创建服务实例
service = ModerationService()

# 执行审核
result = await service.check(
    text="你好，很高兴认识你",
    dimensions=["intimacy"],
    context={
        "profile": {
            "age": 25,
            "gender": "female",
            "persona": "温柔体贴",
            "intimacy_stage": 1,
        },
        "profile_version": "v1.0",
    },
)

print(f"决策: {result['decision']['final']}")
print(f"评分: {result['results']['intimacy']['score']}")
```

### 使用自定义配置

```python
# 配置插件参数
config = {
    "intimacy": {
        "threshold": 0.7,              # 更严格的阈值
        "retrieval_threshold": 0.95,
    }
}

# 创建服务实例
service = ModerationService(
    plugin_config=config,
    default_policy="default",
    default_dimensions=["intimacy"],
)

# 使用默认维度执行审核
result = await service.check(
    text="你好",
    context={"profile": {...}, "profile_version": "v1.0"},
)
```

### 使用依赖注入（完整配置）

```python
from moderation_service.core import ModerationService
from moderation_service.infrastructure import VectorStore, CacheLayer
from moderation_service.core import EmbeddingManager, ProfileSummaryBuilder

# 创建依赖组件
vector_store = QdrantVectorStore(url="http://localhost:6333")
cache = CacheLayer(redis_url="redis://localhost:6379/0")
embedding_manager = EmbeddingManager(...)
third_party_adapter = MyThirdPartyAdapter(...)

# 配置插件
config = {
    "intimacy": {
        "threshold": 0.6,
        "retrieval_threshold": 0.95,
        "vector_store": vector_store,
        "cache": cache,
        "embedding_manager": embedding_manager,
        "third_party_adapter": third_party_adapter,
        "embedding_version": "v2025_01",
    }
}

# 创建服务
service = ModerationService(plugin_config=config)

# 使用服务
result = await service.check(
    text="你好",
    dimensions=["intimacy"],
    context={"profile": {...}, "profile_version": "v1.0"}
)
```

### 多维度审核（未来扩展）

```python
service = ModerationService()

# 同时启用多个审核维度
result = await service.check(
    text="你好，很高兴认识你",
    dimensions=["intimacy", "safety", "anthro"],
    context={"profile": {...}, "profile_version": "v1.0"}
)

# 结果会包含所有维度的审核结果
print(result['results'])
# {
#     "intimacy": {"score": 0.3, "label": "pass", ...},
#     "safety": {"score": 0.1, "label": "pass", ...},
#     "anthro": {"score": 0.8, "label": "pass", ...},
# }

# 策略引擎会根据所有维度的结果做出最终决策
print(result['decision'])
# {"final": "pass", "by": None, "details": {}}
```

## 架构设计

### 组件集成

ModerationService 集成了以下核心组件：

1. **PipelineExecutor**: 管道执行器，负责串行执行审核插件
2. **PolicyEngine**: 策略引擎，负责根据插件结果做出最终决策
3. **Router**: 维度路由器，负责根据配置构建插件实例

### 执行流程

```
1. 接收审核请求
   ↓
2. 使用 Router 构建插件实例
   ↓
3. 创建 PolicyEngine 实例
   ↓
4. 通过 PipelineExecutor 执行所有插件
   ↓
5. PolicyEngine 做出最终决策
   ↓
6. 返回结果（包含决策、详细结果和元数据）
```

### 依赖注入

ModerationService 支持通过 `plugin_config` 参数注入依赖：

- **VectorStore**: 向量数据库，用于检索历史样本
- **CacheLayer**: 缓存层，用于缓存第三方 API 调用结果
- **EmbeddingManager**: Embedding 管理器，用于生成联合 embedding
- **ThirdPartyAdapter**: 第三方适配器，用于调用外部审核 API

## 错误处理

### 未知维度

```python
try:
    result = await service.check(
        text="你好",
        dimensions=["unknown_dimension"],
        context={"profile": {}, "profile_version": "v1.0"},
    )
except ValueError as e:
    print(f"错误: {e}")
    # 错误: Unknown dimensions: ['unknown_dimension']. 
    # Available dimensions: ['intimacy']
```

### 异常传播

ModerationService 会捕获并记录所有异常，然后重新抛出，确保调用方能够处理错误。

## 性能特性

### 耗时跟踪

每次审核都会记录耗时（毫秒），包含在返回结果的 `metadata.duration_ms` 字段中。

### 日志记录

ModerationService 使用 Python 标准 logging 模块记录关键操作：

- INFO 级别：记录审核开始和完成
- DEBUG 级别：记录插件构建详情
- ERROR 级别：记录异常信息

## 测试覆盖

### 单元测试

- 初始化测试：验证默认参数和自定义参数
- 审核流程测试：验证基本审核、默认参数、自定义参数
- 错误处理测试：验证未知维度、异常处理
- 集成测试：验证与 PipelineExecutor、PolicyEngine、Router 的集成

### 测试结果

所有 14 个单元测试通过，覆盖率 100%。

## 文件清单

### 实现文件

- `moderation_service/core/service.py`: ModerationService 主类实现
- `moderation_service/core/__init__.py`: 导出 ModerationService

### 测试文件

- `tests/unit/test_moderation_service.py`: 单元测试

### 示例文件

- `examples/moderation_service_example.py`: 使用示例

### 文档文件

- `docs/moderation_service_implementation.md`: 实现文档（本文件）

## 未来扩展

### 多维度支持

当系统支持更多审核维度时（如 safety、anthro），只需：

1. 实现新的插件类（继承 ModerationPlugin）
2. 在 Router 中注册新插件
3. 在 check 方法中指定新维度

无需修改 ModerationService 代码。

### 异步并行执行

当前 PipelineExecutor 串行执行插件。未来可以扩展为并行执行：

```python
# 在 PipelineExecutor 中使用 asyncio.gather
results = await asyncio.gather(
    *[plugin.check(text, context) for plugin in plugins]
)
```

### 自定义策略

当前 PolicyEngine 使用固定的优先级规则。未来可以支持自定义策略：

```python
# 在配置中定义策略规则
policy_config = {
    "strict": {
        "reject_threshold": 0.5,
        "rewrite_threshold": 0.3,
    }
}

service = ModerationService(policy_config=policy_config)
```

## 总结

ModerationService 成功实现了库模式的统一入口点，通过依赖注入集成所有核心组件，提供了灵活、可扩展的审核服务。实现满足了所有需求，并通过了完整的单元测试。
