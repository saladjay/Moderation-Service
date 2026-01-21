# Task 14 完成总结：可观测性与监控

## 任务概述

实现了 Moderation Service 的可观测性与监控功能，包括结构化日志和指标收集系统。

## 完成的子任务

### 14.1 实现日志记录 ✅

**实现内容**：

1. **结构化日志格式化器** (`StructuredFormatter`)
   - 将日志输出为 JSON 格式
   - 包含时间戳、日志级别、模块信息等标准字段
   - 支持附加自定义字段
   - 自动处理异常信息

2. **结构化日志记录器** (`StructuredLogger`)
   - 提供便捷的日志记录方法
   - 支持附加额外的结构化字段
   - 专用方法：
     - `log_request()` - 记录审核请求
     - `log_response()` - 记录审核响应
     - `log_vector_retrieval()` - 记录向量检索
     - `log_cache_access()` - 记录缓存访问
     - `log_third_party_call()` - 记录第三方 API 调用
     - `log_performance()` - 记录性能指标

3. **日志配置**
   - 支持结构化和非结构化两种格式
   - 可配置日志级别
   - 避免重复添加 handler

**验证需求**：
- ✅ 10.1: 记录每次审核请求的完整输入和输出

### 14.2 实现指标收集 ✅

**实现内容**：

1. **指标快照** (`MetricSnapshot`)
   - 记录某个时间点的所有指标
   - 计算派生指标（命中率、平均值等）
   - 支持转换为字典格式

2. **指标收集器** (`MetricsCollector`)
   - 线程安全的指标收集
   - 支持的指标类型：
     - 请求指标（总数、平均处理时间）
     - 向量检索指标（尝试次数、命中率、相似度、耗时）
     - 缓存指标（尝试次数、命中率）
     - 第三方 API 指标（调用次数、成功率、耗时）
     - 决策指标（pass/warn/rewrite/reject 分布）
   - 提供指标摘要和重置功能

3. **全局指标实例** (`global_metrics`)
   - 单例模式，全局共享
   - 自动集成到核心组件

**验证需求**：
- ✅ 10.2: 记录向量检索的命中率和相似度分布
- ✅ 10.3: 记录第三方 API 调用次数和响应时间
- ✅ 10.4: 记录缓存命中率

## 核心组件集成

### 1. IntimacyChecker

集成了指标收集：

```python
# 向量检索
global_metrics.record_vector_retrieval(
    hit=hit,
    similarity=similarity,
    duration_ms=duration_ms
)

# 缓存访问
global_metrics.record_cache_access(hit=cache_hit)

# 第三方 API 调用
global_metrics.record_third_party_call(
    success=success,
    duration_ms=duration_ms
)
```

### 2. ModerationService

集成了请求和决策指标：

```python
# 记录请求
global_metrics.record_request(duration_ms)

# 记录决策
global_metrics.record_decision(decision["final"])
```

### 3. API 路由

新增指标端点：

- `GET /moderation/metrics` - 获取当前指标
- `POST /moderation/metrics/reset` - 重置指标

## 文件清单

### 新增文件

1. **moderation_service/utils/metrics.py**
   - 指标收集模块
   - 包含 `MetricSnapshot` 和 `MetricsCollector` 类
   - 提供全局 `global_metrics` 实例

2. **tests/unit/test_observability.py**
   - 可观测性功能单元测试
   - 测试结构化日志和指标收集
   - 包含线程安全性测试

3. **examples/observability_example.py**
   - 可观测性功能演示
   - 展示日志记录和指标收集的使用

4. **docs/observability.md**
   - 可观测性功能文档
   - 包含使用指南和最佳实践

### 修改文件

1. **moderation_service/utils/logger.py**
   - 增强为支持结构化日志
   - 新增 `StructuredFormatter` 和 `StructuredLogger`
   - 提供专用日志记录方法

2. **moderation_service/plugins/intimacy.py**
   - 集成指标收集
   - 记录向量检索、缓存访问、第三方调用指标

3. **moderation_service/core/service.py**
   - 集成指标收集
   - 记录请求和决策指标

4. **moderation_service/api/routes.py**
   - 新增 `/moderation/metrics` 端点
   - 新增 `/moderation/metrics/reset` 端点

## 测试结果

所有测试通过：

```
tests/unit/test_observability.py::TestStructuredLogging::test_structured_formatter_basic PASSED
tests/unit/test_observability.py::TestStructuredLogging::test_structured_formatter_with_extra_fields PASSED
tests/unit/test_observability.py::TestStructuredLogging::test_structured_logger_basic PASSED
tests/unit/test_observability.py::TestStructuredLogging::test_structured_logger_request_logging PASSED
tests/unit/test_observability.py::TestStructuredLogging::test_structured_logger_response_logging PASSED
tests/unit/test_observability.py::TestStructuredLogging::test_structured_logger_vector_retrieval PASSED
tests/unit/test_observability.py::TestStructuredLogging::test_structured_logger_cache_access PASSED
tests/unit/test_observability.py::TestStructuredLogging::test_structured_logger_third_party_call PASSED
tests/unit/test_observability.py::TestMetricsCollector::test_metrics_collector_initialization PASSED
tests/unit/test_observability.py::TestMetricsCollector::test_record_request PASSED
tests/unit/test_observability.py::TestMetricsCollector::test_record_vector_retrieval PASSED
tests/unit/test_observability.py::TestMetricsCollector::test_record_cache_access PASSED
tests/unit/test_observability.py::TestMetricsCollector::test_record_third_party_call PASSED
tests/unit/test_observability.py::TestMetricsCollector::test_record_decision PASSED
tests/unit/test_observability.py::TestMetricsCollector::test_get_summary PASSED
tests/unit/test_observability.py::TestMetricsCollector::test_reset_metrics PASSED
tests/unit/test_observability.py::TestMetricsCollector::test_metric_snapshot_to_dict PASSED
tests/unit/test_observability.py::TestMetricsCollector::test_thread_safety PASSED
tests/unit/test_observability.py::TestGlobalMetrics::test_global_metrics_exists PASSED
tests/unit/test_observability.py::TestGlobalMetrics::test_global_metrics_can_record PASSED

20 passed in 1.23s
```

## 使用示例

### 结构化日志

```python
from moderation_service.utils.logger import get_structured_logger

logger = get_structured_logger("my_module")

# 记录审核请求
logger.log_request(
    text="你好，很高兴认识你",
    dimensions=["intimacy"],
    context={"profile": {...}, "profile_version": "v1.0"},
    policy="default"
)

# 记录向量检索
logger.log_vector_retrieval(
    dimension="intimacy",
    hit=True,
    similarity=0.95,
    duration_ms=50.0
)
```

### 指标收集

```python
from moderation_service.utils.metrics import global_metrics

# 获取指标摘要
summary = global_metrics.get_summary()
print(summary)

# 输出示例：
# {
#   "total_requests": 100,
#   "vector_retrieval": {
#     "attempts": 100,
#     "hits": 70,
#     "hit_rate": 0.7,
#     "avg_similarity": 0.95
#   },
#   "cache": {
#     "attempts": 30,
#     "hits": 24,
#     "hit_rate": 0.8
#   },
#   ...
# }
```

### API 端点

```bash
# 获取指标
curl http://localhost:8000/moderation/metrics

# 重置指标
curl -X POST http://localhost:8000/moderation/metrics/reset
```

## 关键特性

### 1. 结构化日志

- **JSON 格式**：便于日志收集系统解析
- **时间戳**：使用 UTC 时区
- **额外字段**：支持附加自定义字段
- **异常处理**：自动格式化异常信息

### 2. 指标收集

- **线程安全**：使用锁保护共享状态
- **实时统计**：自动计算派生指标
- **全局共享**：单例模式，所有组件共享
- **可重置**：支持重置指标用于测试

### 3. 自动集成

- **透明集成**：核心组件自动记录指标
- **零配置**：开箱即用
- **低开销**：最小化性能影响

## 监控最佳实践

### 1. 定期导出指标

```python
async def export_metrics():
    while True:
        summary = global_metrics.get_summary()
        send_to_monitoring_system(summary)
        await asyncio.sleep(60)
```

### 2. 设置告警

- 向量检索命中率 < 50%
- 缓存命中率 < 70%
- 第三方 API 失败率 > 5%
- 平均请求处理时间 > 500ms

### 3. 成本优化

监控第三方 API 调用次数，评估向量检索和缓存的效果：

```python
snapshot = global_metrics.get_snapshot()
saved_calls = snapshot.total_requests - snapshot.third_party_calls
print(f"节省的第三方 API 调用: {saved_calls}")
```

## 技术亮点

1. **结构化日志**：JSON 格式，便于日志收集和分析
2. **线程安全**：使用锁保护共享状态，支持并发访问
3. **派生指标**：自动计算命中率、平均值等派生指标
4. **时区感知**：使用 UTC 时区，避免时区问题
5. **零配置**：自动集成到核心组件，开箱即用

## 验证需求完成情况

- ✅ **10.1**: 记录每次审核请求的完整输入和输出
- ✅ **10.2**: 记录向量检索的命中率和相似度分布
- ✅ **10.3**: 记录第三方 API 调用次数和响应时间
- ✅ **10.4**: 记录缓存命中率

## 后续建议

1. **集成监控系统**
   - 将指标导出到 Prometheus、CloudWatch 等监控系统
   - 设置告警规则

2. **日志收集**
   - 将结构化日志发送到 ELK、Splunk 等日志系统
   - 建立日志查询和分析流程

3. **性能优化**
   - 基于指标分析性能瓶颈
   - 优化向量检索、缓存策略

4. **成本优化**
   - 监控第三方 API 调用成本
   - 调整向量检索阈值和缓存 TTL

## 相关文档

- [可观测性文档](observability.md)
- [API 使用指南](api_usage.md)
- [Moderation Service 实现](moderation_service_implementation.md)
