# 可观测性与监控

本文档介绍 Moderation Service 的可观测性功能，包括结构化日志和指标收集。

## 概述

Moderation Service 提供了完整的可观测性支持，帮助开发者和运维人员：

- **监控服务性能**：跟踪请求处理时间、向量检索耗时、第三方 API 调用耗时
- **分析业务指标**：统计向量检索命中率、缓存命中率、决策分布
- **排查问题**：通过结构化日志快速定位问题
- **优化成本**：监控第三方 API 调用次数，评估向量检索和缓存的效果

## 结构化日志

### 基本使用

```python
from moderation_service.utils.logger import get_structured_logger

# 获取结构化日志记录器
logger = get_structured_logger("my_module")

# 记录基本日志
logger.info("Application started", version="1.0.0", environment="production")

# 记录带有额外字段的日志
logger.error("Database connection failed", 
             host="localhost", 
             port=5432, 
             retry_count=3)
```

### 日志格式

结构化日志以 JSON 格式输出，便于日志收集系统（如 ELK、Splunk）解析：

```json
{
  "timestamp": "2025-01-20T10:30:45.123456Z",
  "level": "INFO",
  "logger": "moderation_service",
  "message": "Moderation request received",
  "module": "service",
  "function": "check",
  "line": 123,
  "text_length": 50,
  "dimensions": ["intimacy"],
  "policy": "default"
}
```

### 专用日志方法

#### 记录审核请求

```python
logger.log_request(
    text="你好，很高兴认识你",
    dimensions=["intimacy"],
    context={"profile": {...}, "profile_version": "v1.0"},
    policy="default"
)
```

#### 记录审核响应

```python
logger.log_response(
    decision={"final": "pass", "by": None},
    results={"intimacy": {"score": 0.3, "label": "pass"}},
    duration_ms=123.45
)
```

#### 记录向量检索

```python
logger.log_vector_retrieval(
    dimension="intimacy",
    hit=True,
    similarity=0.95,
    duration_ms=50.0
)
```

#### 记录缓存访问

```python
logger.log_cache_access(
    dimension="intimacy",
    hit=True,
    key="abc123def456"
)
```

#### 记录第三方 API 调用

```python
logger.log_third_party_call(
    dimension="intimacy",
    provider="openai",
    success=True,
    duration_ms=200.0,
    error=None
)
```

#### 记录性能指标

```python
logger.log_performance(
    operation="moderation_check",
    duration_ms=123.45,
    text_length=100,
    dimensions_count=1
)
```

## 指标收集

### 全局指标收集器

系统提供了一个全局指标收集器 `global_metrics`，自动收集各项指标：

```python
from moderation_service.utils.metrics import global_metrics

# 获取指标摘要
summary = global_metrics.get_summary()
print(summary)

# 重置指标
global_metrics.reset()
```

### 指标类型

#### 1. 请求指标

- **total_requests**: 总请求数
- **avg_request_duration_ms**: 平均请求处理时间（毫秒）
- **requests_per_second**: 每秒请求数

#### 2. 向量检索指标

- **vector_retrieval_attempts**: 向量检索尝试次数
- **vector_retrieval_hits**: 向量检索命中次数
- **vector_hit_rate**: 向量检索命中率（0-1）
- **avg_vector_similarity**: 平均向量相似度（命中时）
- **avg_vector_duration_ms**: 平均向量检索耗时（毫秒）

#### 3. 缓存指标

- **cache_attempts**: 缓存访问次数
- **cache_hits**: 缓存命中次数
- **cache_hit_rate**: 缓存命中率（0-1）

#### 4. 第三方 API 指标

- **third_party_calls**: 第三方 API 调用次数
- **third_party_successes**: 成功次数
- **third_party_failures**: 失败次数
- **third_party_success_rate**: 成功率（0-1）
- **avg_third_party_duration_ms**: 平均调用耗时（毫秒）

#### 5. 决策指标

- **decisions_pass**: Pass 决策数量
- **decisions_warn**: Warn 决策数量
- **decisions_rewrite**: Rewrite 决策数量
- **decisions_reject**: Reject 决策数量

### 指标摘要示例

```json
{
  "timestamp": "2025-01-20T10:30:45.123456Z",
  "total_requests": 100,
  "vector_retrieval": {
    "attempts": 100,
    "hits": 70,
    "hit_rate": 0.7,
    "avg_similarity": 0.95,
    "avg_duration_ms": 50.0
  },
  "cache": {
    "attempts": 30,
    "hits": 24,
    "hit_rate": 0.8
  },
  "third_party": {
    "calls": 6,
    "successes": 6,
    "failures": 0,
    "success_rate": 1.0,
    "avg_duration_ms": 200.0
  },
  "decisions": {
    "pass": 85,
    "warn": 10,
    "rewrite": 3,
    "reject": 2
  },
  "performance": {
    "avg_request_duration_ms": 123.45
  },
  "uptime_seconds": 3600.0,
  "requests_per_second": 0.028
}
```

## API 端点

### 获取指标

```bash
GET /moderation/metrics
```

返回当前收集的所有指标。

**响应示例**：

```json
{
  "timestamp": "2025-01-20T10:30:45.123456Z",
  "total_requests": 100,
  "vector_retrieval": {...},
  "cache": {...},
  "third_party": {...},
  "decisions": {...},
  "performance": {...}
}
```

### 重置指标

```bash
POST /moderation/metrics/reset
```

重置所有收集的指标（用于测试或定期清理）。

**响应示例**：

```json
{
  "status": "metrics reset successfully"
}
```

## 自动集成

### ModerationService

`ModerationService` 自动集成了指标收集：

```python
from moderation_service.core.service import ModerationService

service = ModerationService()

# 执行审核（自动记录指标）
result = await service.check(
    text="你好",
    dimensions=["intimacy"],
    context={...}
)

# 指标已自动记录：
# - 请求数 +1
# - 请求处理时间
# - 决策结果
```

### IntimacyChecker

`IntimacyChecker` 自动记录：

- 向量检索指标（尝试次数、命中率、相似度、耗时）
- 缓存访问指标（尝试次数、命中率）
- 第三方 API 调用指标（调用次数、成功率、耗时）

## 监控最佳实践

### 1. 定期导出指标

建议定期（如每分钟）导出指标到监控系统：

```python
import asyncio
from moderation_service.utils.metrics import global_metrics

async def export_metrics():
    while True:
        summary = global_metrics.get_summary()
        # 发送到监控系统（如 Prometheus、CloudWatch）
        send_to_monitoring_system(summary)
        await asyncio.sleep(60)  # 每分钟导出一次
```

### 2. 设置告警

基于关键指标设置告警：

- **向量检索命中率 < 50%**：可能需要增加样本或调整相似度阈值
- **缓存命中率 < 70%**：可能需要增加缓存 TTL 或容量
- **第三方 API 失败率 > 5%**：可能存在网络或服务问题
- **平均请求处理时间 > 500ms**：性能下降，需要优化

### 3. 成本优化

监控第三方 API 调用次数，评估向量检索和缓存的效果：

```python
snapshot = global_metrics.get_snapshot()

# 计算成本节省
total_checks = snapshot.total_requests
vector_hits = snapshot.vector_retrieval_hits
cache_hits = snapshot.cache_hits
third_party_calls = snapshot.third_party_calls

# 如果没有向量检索和缓存，所有请求都需要调用第三方 API
potential_calls = total_checks
actual_calls = third_party_calls
saved_calls = potential_calls - actual_calls

print(f"节省的第三方 API 调用: {saved_calls} ({saved_calls/potential_calls:.1%})")
```

### 4. 性能分析

分析各个环节的耗时，找出性能瓶颈：

```python
snapshot = global_metrics.get_snapshot()

print(f"平均请求处理时间: {snapshot.avg_request_duration_ms:.2f} ms")
print(f"平均向量检索时间: {snapshot.avg_vector_duration_ms:.2f} ms")
print(f"平均第三方调用时间: {snapshot.avg_third_party_duration_ms:.2f} ms")

# 如果向量检索时间过长，考虑：
# - 优化向量维度
# - 使用更快的向量数据库
# - 增加索引

# 如果第三方调用时间过长，考虑：
# - 增加超时时间
# - 使用更快的第三方服务
# - 增加缓存 TTL
```

## 日志收集

### ELK Stack

结构化日志可以直接发送到 Elasticsearch：

```python
import logging
from moderation_service.utils.logger import StructuredFormatter

# 配置 Elasticsearch handler
handler = ElasticsearchHandler(
    hosts=["localhost:9200"],
    index_name="moderation-logs"
)
handler.setFormatter(StructuredFormatter())

logger = logging.getLogger("moderation_service")
logger.addHandler(handler)
```

### CloudWatch Logs

在 AWS 环境中，可以使用 CloudWatch Logs：

```python
import watchtower
from moderation_service.utils.logger import StructuredFormatter

handler = watchtower.CloudWatchLogHandler(
    log_group="moderation-service",
    stream_name="production"
)
handler.setFormatter(StructuredFormatter())

logger = logging.getLogger("moderation_service")
logger.addHandler(handler)
```

## 验证需求

本实现验证了以下需求：

- **10.1**: 记录每次审核请求的完整输入和输出
- **10.2**: 记录向量检索的命中率和相似度分布
- **10.3**: 记录第三方 API 调用次数和响应时间
- **10.4**: 记录缓存命中率

## 示例代码

完整示例请参考：

- `examples/observability_example.py` - 可观测性功能演示
- `tests/unit/test_observability.py` - 单元测试

## 相关文档

- [API 使用指南](api_usage.md)
- [数据库实现](database_implementation.md)
- [Moderation Service 实现](moderation_service_implementation.md)
