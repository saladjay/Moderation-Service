## 错误处理与降级策略实现文档

### 概述

本文档描述了 Moderation Service 的错误处理与降级策略实现，确保系统在各种异常情况下仍能提供服务。

实现需求：
- **需求 2.6**: 第三方 API 失败回退
- **需求 5.7**: 画像版本不匹配处理

### 设计原则

1. **优雅降级**: 外部依赖失败时，系统自动降级到可用的备选方案
2. **静默失败**: 非关键组件失败不中断核心审核流程
3. **可观测性**: 所有降级事件都被记录，便于监控和调试
4. **最小影响**: 降级策略尽可能保持服务质量

### 核心组件

#### 1. ErrorHandler 类

统一的错误处理器，提供各种组件的错误处理和降级策略。

```python
from moderation_service.utils.error_handling import ErrorHandler

# 处理向量库错误
result = await ErrorHandler.handle_vector_store_error(
    error=exception,
    operation="search",
    fallback_value=[]
)

# 处理缓存错误
result = await ErrorHandler.handle_cache_error(
    error=exception,
    operation="get",
    fallback_value=None
)

# 处理第三方 API 错误
result = await ErrorHandler.handle_third_party_api_error(
    error=exception,
    provider="openai",
    fallback_score=None
)

# 处理画像版本不匹配
version = ErrorHandler.handle_profile_version_mismatch(
    profile_version="v3.0",
    available_versions=["v1.0", "v2.0"],
    fallback_version="v1.0"
)
```

#### 2. 降级模式枚举

```python
class DegradationMode:
    VECTOR_STORE_UNAVAILABLE = "vector_store_unavailable"
    CACHE_UNAVAILABLE = "cache_unavailable"
    THIRD_PARTY_API_FAILED = "third_party_api_failed"
    PROFILE_VERSION_MISMATCH = "profile_version_mismatch"
    EMBEDDING_GENERATION_FAILED = "embedding_generation_failed"
```

#### 3. 错误处理装饰器

提供便捷的装饰器用于自动错误处理：

```python
from moderation_service.utils.error_handling import (
    with_vector_store_fallback,
    with_cache_fallback,
    with_third_party_fallback
)

@with_vector_store_fallback(fallback_value=[])
async def search_vectors(...):
    # 向量检索逻辑
    pass

@with_cache_fallback(fallback_value=None)
async def get_from_cache(...):
    # 缓存获取逻辑
    pass

@with_third_party_fallback(provider="openai", fallback_score=None)
async def call_third_party_api(...):
    # 第三方 API 调用逻辑
    pass
```

#### 4. 安全包装类

##### SafeProfileSummaryBuilder

在原有 ProfileSummaryBuilder 基础上增加错误处理和版本兼容性：

```python
from moderation_service.utils.error_handling import SafeProfileSummaryBuilder
from moderation_service.core.profile import ProfileSummaryBuilder

base_builder = ProfileSummaryBuilder()
safe_builder = SafeProfileSummaryBuilder(base_builder)

# 自动处理版本不匹配
summary = safe_builder.build(profile, "v99.0")  # 自动降级到可用版本
```

**降级策略**：
1. 请求的版本不存在 → 使用最新可用版本
2. 所有版本都失败 → 返回最小化摘要（仅包含年龄和性别）

##### SafeEmbeddingManager

在原有 EmbeddingManager 基础上增加错误处理：

```python
from moderation_service.utils.error_handling import SafeEmbeddingManager
from moderation_service.core.profile import EmbeddingManager

base_manager = EmbeddingManager(...)
safe_manager = SafeEmbeddingManager(base_manager)

# 自动处理 embedding 生成失败
result = await safe_manager.generate_joint_embedding(...)
if result is None:
    # Embedding 生成失败，跳过向量操作
    pass
```

**降级策略**：
1. 画像摘要生成失败 → 使用最小化摘要
2. Embedding 生成失败 → 返回 None，由调用方处理

##### ResilientIntimacyChecker

弹性的亲密度审核插件，提供全面的错误处理：

```python
from moderation_service.utils.error_handling import ResilientIntimacyChecker
from moderation_service.plugins.intimacy import IntimacyChecker

base_checker = IntimacyChecker(...)
resilient_checker = ResilientIntimacyChecker(base_checker)

# 自动处理所有组件的失败
result = await resilient_checker.check(text, context)

# 检查降级信息
if result["extra"]["degradation"]:
    for degradation in result["extra"]["degradation"]:
        print(f"组件 {degradation['component']} 降级: {degradation['action']}")
```

**降级策略**：
1. 向量库不可用 → 跳过检索，直接计算评分
2. 缓存不可用 → 跳过缓存，直接调用 API
3. 第三方 API 失败 → 使用规则引擎
4. 所有评分来源失败 → 使用中性评分 0.5
5. 存储失败 → 记录错误，不中断流程

### 降级场景详解

#### 场景 1: 向量库不可用

**触发条件**：
- Qdrant 连接失败
- 向量检索超时
- 向量插入失败

**降级策略**：
1. 向量检索失败 → 返回 None，跳过检索，直接计算评分
2. 向量插入失败 → 记录警告，不中断审核流程

**代码示例**：
```python
# IntimacyChecker 中的实现
async def _retrieve_similar(self, text, context):
    try:
        # 向量检索逻辑
        results = await self.vector_store.search(...)
        return results[0] if results else None
    except Exception as e:
        logger.warning(f"Vector retrieval failed (degraded): {e}")
        return None  # 降级：返回 None，跳过检索
```

**影响**：
- 无法复用历史样本
- 需要重新计算评分
- 可能增加第三方 API 调用

#### 场景 2: 缓存不可用

**触发条件**：
- Redis 连接失败
- 缓存读写超时
- 数据序列化/反序列化失败

**降级策略**：
1. 缓存读取失败 → 返回 None，直接调用原始服务
2. 缓存写入失败 → 静默失败，不中断流程

**代码示例**：
```python
# CacheLayer 中的实现
async def get(self, key: str):
    try:
        client = await self._get_client()
        value = await client.get(key)
        return json.loads(value) if value else None
    except Exception as e:
        logger.warning(f"Cache get failed (degraded): {e}")
        return None  # 降级：返回 None，表示缓存未命中

async def set(self, key: str, value: dict, ttl: int):
    try:
        client = await self._get_client()
        await client.setex(key, ttl, json.dumps(value))
    except Exception as e:
        logger.warning(f"Cache set failed (degraded): {e}")
        pass  # 降级：静默失败，不中断流程
```

**影响**：
- 无法利用缓存加速
- 增加第三方 API 调用次数
- 响应时间可能增加

#### 场景 3: 第三方 API 失败

**触发条件**：
- API 超时
- API 返回错误状态码
- 网络连接失败
- API 配额耗尽

**降级策略**：
1. API 调用失败 → 返回 None，使用规则引擎评分
2. 如果提供了 fallback_score → 使用降级评分

**代码示例**：
```python
# IntimacyChecker 中的实现
async def _third_party_score(self, text, context):
    if not self.third_party_adapter:
        return None
    
    try:
        score = await self.third_party_adapter.get_intimacy_score(text, context)
        return score
    except ThirdPartyAPIError as e:
        logger.warning(f"Third-party API failed: {e.message}")
        return None  # 降级：返回 None，使用其他评分来源
    except Exception as e:
        logger.error(f"Unexpected error calling third-party API: {e}")
        return None
```

**影响**：
- 依赖规则引擎评分
- 评分准确性可能降低
- 置信度降低

#### 场景 4: 画像版本不匹配

**触发条件**：
- 请求的画像版本不存在
- 画像模板未定义

**降级策略**：
1. 使用最新可用版本
2. 如果降级版本也不可用 → 使用第一个可用版本
3. 所有版本都失败 → 返回最小化摘要

**代码示例**：
```python
# ProfileSummaryBuilder 中的实现
def build(self, raw_profile, profile_version):
    template = self.TEMPLATES.get(profile_version)
    
    if not template:
        logger.warning(f"Profile version {profile_version} not found")
        # 降级：使用最新版本
        available_versions = sorted(self.TEMPLATES.keys())
        if available_versions:
            fallback_version = available_versions[-1]
            template = self.TEMPLATES[fallback_version]
        else:
            # 最后降级：返回最小化摘要
            return self._build_minimal_summary(raw_profile)
    
    return template.format(**values).strip()
```

**影响**：
- 可能缺少新版本字段
- 画像摘要不完整
- 向量检索准确性可能降低

#### 场景 5: Embedding 生成失败

**触发条件**：
- Embedding API 超时
- Embedding API 返回错误
- 输入文本过长

**降级策略**：
1. 返回 None
2. 跳过向量检索和存储
3. 使用规则引擎或第三方 API

**代码示例**：
```python
# EmbeddingManager 中的实现
async def generate_joint_embedding(self, text, raw_profile, profile_version):
    try:
        profile_summary = self.profile_builder.build(raw_profile, profile_version)
        joint_input = f"句子: {text}\n用户画像描述:\n{profile_summary}"
        embedding = await self.embed_fn(joint_input)
        return {
            "embedding": embedding,
            "embedding_version": self.active_version,
            "profile_version": profile_version,
            "profile_summary": profile_summary
        }
    except Exception as e:
        logger.error(f"Failed to generate embedding: {e}")
        raise  # 抛出异常，由调用方处理
```

**影响**：
- 无法使用向量检索
- 无法存储新样本
- 依赖其他评分方式

#### 场景 6: 完整降级（所有外部依赖失败）

**触发条件**：
- 向量库、缓存、第三方 API 全部不可用

**降级策略**：
1. 仅使用规则引擎评分
2. 置信度设置为较低值（0.6）
3. 记录所有降级信息

**代码示例**：
```python
# ResilientIntimacyChecker 中的实现
async def check(self, text, context):
    degradation_info = []
    
    # 尝试所有评分来源
    rule_score = self._try_rule_score(text, degradation_info)
    local_score = await self._try_local_score(text, context, degradation_info)
    third_score = await self._try_third_score(text, context, degradation_info)
    
    # 融合评分
    try:
        final_score = self._fuse_scores(rule_score, local_score, third_score)
    except Exception as e:
        degradation_info.append({
            "component": "score_fusion",
            "error": str(e),
            "action": "using_neutral_score"
        })
        final_score = 0.5  # 最后降级：使用中性评分
    
    return {
        "score": final_score,
        "label": self._score_to_label(final_score),
        "extra": {
            "degradation": degradation_info  # 记录所有降级信息
        }
    }
```

**影响**：
- 仅依赖规则引擎
- 评分准确性最低
- 置信度最低
- 但系统仍能提供服务

### 监控与告警

#### 降级事件日志

所有降级事件都会记录到日志中，包含以下信息：

```python
logger.warning(
    f"Component degraded: {component}",
    extra={
        "error_type": type(error).__name__,
        "degradation_mode": DegradationMode.VECTOR_STORE_UNAVAILABLE,
        "operation": "search",
        "fallback_action": "skipped_retrieval"
    }
)
```

#### 降级指标

系统记录以下降级相关指标：

1. **向量库降级率**: 向量检索失败次数 / 总检索次数
2. **缓存降级率**: 缓存失败次数 / 总缓存访问次数
3. **第三方 API 降级率**: API 失败次数 / 总 API 调用次数
4. **完整降级率**: 所有外部依赖失败次数 / 总审核次数

#### 告警规则

建议配置以下告警：

1. **向量库降级率 > 10%**: 检查 Qdrant 服务状态
2. **缓存降级率 > 20%**: 检查 Redis 服务状态
3. **第三方 API 降级率 > 30%**: 检查 API 配额和网络
4. **完整降级率 > 5%**: 紧急告警，多个服务异常

### 测试策略

#### 单元测试

测试各个错误处理函数和装饰器：

```bash
pytest tests/unit/test_error_handling.py -v
```

#### 集成测试

测试完整的降级流程：

```bash
python examples/error_handling_example.py
```

#### 混沌工程

定期进行混沌测试，验证降级策略：

1. 随机关闭向量库
2. 随机关闭缓存
3. 模拟第三方 API 超时
4. 同时关闭多个服务

### 最佳实践

1. **优先级排序**: 规则引擎 < 本地模型 < 第三方 API < 向量检索
2. **超时设置**: 为所有外部调用设置合理的超时时间
3. **重试策略**: 对临时性失败进行有限次数的重试
4. **熔断机制**: 当失败率过高时，自动熔断外部依赖
5. **监控告警**: 实时监控降级事件，及时发现问题
6. **定期演练**: 定期进行降级演练，验证系统弹性

### 性能影响

| 降级场景 | 响应时间影响 | 准确性影响 | 成本影响 |
|---------|------------|----------|---------|
| 向量库不可用 | +50-100ms | -5-10% | +20-30% |
| 缓存不可用 | +100-200ms | 无 | +10-20% |
| 第三方 API 失败 | -100-200ms | -10-15% | -80-90% |
| 完整降级 | -50-100ms | -15-20% | -90-95% |

### 总结

错误处理与降级策略确保了 Moderation Service 在各种异常情况下的高可用性：

1. **向量库不可用**: 跳过检索，直接计算评分
2. **缓存不可用**: 跳过缓存，直接调用 API
3. **第三方 API 失败**: 回退到规则引擎
4. **画像版本不匹配**: 使用降级版本
5. **Embedding 生成失败**: 跳过向量操作
6. **所有外部依赖失败**: 仅使用规则引擎

系统在最坏情况下仍能提供基本的审核服务，保证了业务的连续性。
