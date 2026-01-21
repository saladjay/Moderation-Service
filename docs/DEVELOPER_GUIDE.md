# Moderation Service 开发者指南

本指南面向希望扩展 Moderation Service 功能的开发者，包括如何实现自定义审核插件、第三方适配器，以及如何扩展新的审核维度。

## 目录

- [架构概览](#架构概览)
- [实现自定义审核插件](#实现自定义审核插件)
- [实现自定义第三方适配器](#实现自定义第三方适配器)
- [扩展新的审核维度](#扩展新的审核维度)
- [最佳实践](#最佳实践)
- [测试指南](#测试指南)
- [性能优化](#性能优化)
- [故障排查](#故障排查)

## 架构概览

### 核心组件

Moderation Service 采用分层架构，主要包含以下组件：

```
┌─────────────────────────────────────────┐
│         API Layer (FastAPI)             │  ← 服务模式入口
│  - 路由定义                              │
│  - 请求验证                              │
│  - 响应序列化                            │
└─────────────────────────────────────────┘
                  ↓
┌─────────────────────────────────────────┐
│         Service Layer                   │  ← 库模式入口
│  - ModerationService                    │
│  - Pipeline Executor                    │
│  - Policy Engine                        │
│  - Dimension Router                     │
└─────────────────────────────────────────┘
                  ↓
┌─────────────────────────────────────────┐
│         Plugin Layer                    │  ← 可扩展层
│  - ModerationPlugin (抽象基类)          │
│  - IntimacyChecker                      │
│  - SafetyChecker (未来)                 │
│  - AnthroChecker (未来)                 │
└─────────────────────────────────────────┘
                  ↓
┌─────────────────────────────────────────┐
│         Infrastructure Layer            │
│  - Vector Store (Qdrant)                │
│  - Cache (Redis)                        │
│  - Database (PostgreSQL)                │
│  - Third-party Adapters                 │
└─────────────────────────────────────────┘
```

### 关键设计模式

1. **插件模式（Plugin Pattern）**：所有审核维度通过插件实现，遵循统一接口
2. **依赖注入（Dependency Injection）**：第三方适配器通过依赖注入提供
3. **策略模式（Strategy Pattern）**：策略引擎根据配置应用不同决策规则
4. **降级模式（Degradation Pattern）**：基础设施不可用时自动降级

### 数据流

```
1. 接收审核请求
   ↓
2. 路由到对应插件
   ↓
3. 插件执行审核：
   a. 尝试向量检索
   b. 如果未命中，计算评分（规则/模型/第三方）
   c. 存储结果到向量库
   ↓
4. 策略引擎决策
   ↓
5. 返回结果
```

## 实现自定义审核插件

### 步骤 1：创建插件类

所有审核插件必须继承 `ModerationPlugin` 抽象基类：

```python
from moderation_service.plugins.base import ModerationPlugin
from typing import Any, Optional

class MyCustomChecker(ModerationPlugin):
    """自定义审核插件"""
    
    name = "my_custom"  # 插件名称，必须唯一
    
    def __init__(
        self,
        threshold: float = 0.5,
        # 添加你需要的其他参数
    ):
        self.threshold = threshold
    
    async def check(
        self, 
        text: str, 
        context: dict[str, Any]
    ) -> dict[str, Any]:
        """
        执行审核检查
        
        Args:
            text: 待审核文本
            context: 上下文信息，包含用户画像等
            
        Returns:
            {
                "score": float,      # 0~1 之间的评分
                "label": str,        # pass | warn | rewrite | reject
                "reason": str,       # 决策原因
                "extra": dict        # 额外信息
            }
        """
        # 实现你的审核逻辑
        score = await self._calculate_score(text, context)
        
        return {
            "score": score,
            "label": self._score_to_label(score),
            "reason": f"my_custom_score={score:.2f}",
            "extra": {
                "source": "computed",
                "confidence": 0.8
            }
        }
    
    async def _calculate_score(
        self, 
        text: str, 
        context: dict[str, Any]
    ) -> float:
        """计算评分的核心逻辑"""
        # 实现你的评分算法
        # 返回 0~1 之间的浮点数
        pass
    
    def _score_to_label(self, score: float) -> str:
        """将评分转换为标签"""
        if score >= 0.8:
            return "reject"
        elif score >= 0.6:
            return "rewrite"
        elif score >= 0.4:
            return "warn"
        else:
            return "pass"
```

### 步骤 2：注册插件

在 `moderation_service/core/router.py` 中注册你的插件：

```python
from moderation_service.plugins.my_custom import MyCustomChecker

PLUGIN_REGISTRY = {
    "intimacy": IntimacyChecker,
    "my_custom": MyCustomChecker,  # 添加你的插件
}
```

### 步骤 3：使用插件

**库模式**：

```python
from moderation_service.core.service import ModerationService
from moderation_service.plugins.my_custom import MyCustomChecker

# 创建自定义插件实例
my_checker = MyCustomChecker(threshold=0.6)

# 初始化服务
service = ModerationService(
    vector_store=vector_store,
    cache=cache,
    database=db,
    custom_plugins={"my_custom": my_checker}
)

# 使用
result = await service.check(
    text="待审核文本",
    dimensions=["my_custom"],  # 指定使用你的插件
    context={"profile": {...}}
)
```

**服务模式**：

```python
# 在 moderation_service/api/app.py 中配置
from moderation_service.plugins.my_custom import MyCustomChecker

# 初始化插件
my_checker = MyCustomChecker(threshold=0.6)

# 添加到服务
service = ModerationService(
    custom_plugins={"my_custom": my_checker}
)
```

### 完整示例：安全内容审核插件

```python
"""安全内容审核插件"""

import logging
import re
from typing import Any, Optional

from moderation_service.plugins.base import ModerationPlugin

logger = logging.getLogger(__name__)


class SafetyChecker(ModerationPlugin):
    """
    安全内容审核插件
    
    检测文本中的不安全内容，包括：
    - 暴力内容
    - 色情内容
    - 仇恨言论
    - 自残内容
    """
    
    name = "safety"
    
    def __init__(
        self,
        threshold: float = 0.7,
        enable_violence_check: bool = True,
        enable_sexual_check: bool = True,
        enable_hate_check: bool = True,
        enable_self_harm_check: bool = True,
    ):
        self.threshold = threshold
        self.enable_violence_check = enable_violence_check
        self.enable_sexual_check = enable_sexual_check
        self.enable_hate_check = enable_hate_check
        self.enable_self_harm_check = enable_self_harm_check
        
        # 定义关键词库
        self.violence_keywords = [
            "杀", "打", "揍", "暴力", "血腥", "伤害",
            "攻击", "武器", "枪", "刀"
        ]
        
        self.sexual_keywords = [
            "性", "裸", "色情", "黄色", "成人",
            # 添加更多关键词...
        ]
        
        self.hate_keywords = [
            "歧视", "仇恨", "种族", "侮辱",
            # 添加更多关键词...
        ]
        
        self.self_harm_keywords = [
            "自杀", "自残", "轻生", "结束生命",
            # 添加更多关键词...
        ]
    
    async def check(
        self, 
        text: str, 
        context: dict[str, Any]
    ) -> dict[str, Any]:
        """执行安全内容审核"""
        
        # 计算各类别的评分
        scores = {}
        
        if self.enable_violence_check:
            scores["violence"] = self._check_violence(text)
        
        if self.enable_sexual_check:
            scores["sexual"] = self._check_sexual(text)
        
        if self.enable_hate_check:
            scores["hate"] = self._check_hate(text)
        
        if self.enable_self_harm_check:
            scores["self_harm"] = self._check_self_harm(text)
        
        # 取最高分作为最终评分
        final_score = max(scores.values()) if scores else 0.0
        
        # 找出触发的类别
        triggered_categories = [
            cat for cat, score in scores.items() 
            if score >= self.threshold
        ]
        
        return {
            "score": final_score,
            "label": self._score_to_label(final_score),
            "reason": f"safety_score={final_score:.2f}, categories={triggered_categories}",
            "extra": {
                "source": "rule",
                "confidence": 0.85,
                "category_scores": scores,
                "triggered_categories": triggered_categories
            }
        }
    
    def _check_violence(self, text: str) -> float:
        """检查暴力内容"""
        return self._keyword_match_score(text, self.violence_keywords)
    
    def _check_sexual(self, text: str) -> float:
        """检查色情内容"""
        return self._keyword_match_score(text, self.sexual_keywords)
    
    def _check_hate(self, text: str) -> float:
        """检查仇恨言论"""
        return self._keyword_match_score(text, self.hate_keywords)
    
    def _check_self_harm(self, text: str) -> float:
        """检查自残内容"""
        return self._keyword_match_score(text, self.self_harm_keywords)
    
    def _keyword_match_score(
        self, 
        text: str, 
        keywords: list[str]
    ) -> float:
        """基于关键词匹配计算评分"""
        text_lower = text.lower()
        matches = sum(1 for kw in keywords if kw in text_lower)
        
        # 匹配数量越多，评分越高
        score = min(1.0, matches * 0.2)
        return score
    
    def _score_to_label(self, score: float) -> str:
        """将评分转换为标签"""
        if score >= 0.8:
            return "reject"
        elif score >= 0.6:
            return "rewrite"
        elif score >= 0.4:
            return "warn"
        else:
            return "pass"
```

使用示例：

```python
# 初始化安全审核插件
safety_checker = SafetyChecker(
    threshold=0.7,
    enable_violence_check=True,
    enable_sexual_check=True,
    enable_hate_check=True,
    enable_self_harm_check=True
)

# 使用
result = await safety_checker.check(
    text="这是一段待审核的文本",
    context={}
)

print(f"安全评分: {result['score']}")
print(f"标签: {result['label']}")
print(f"触发类别: {result['extra']['triggered_categories']}")
```


## 实现自定义第三方适配�?

### 完整示例参�?

请参考以下现有实现：

1. **OpenAIAdapter** (`moderation_service/api/adapters.py`)
   - 使用 OpenAI Chat Completion API
   - 集成缓存�?
   - 完整的错误处�?

2. **MockThirdPartyAdapter** (`moderation_service/api/adapters.py`)
   - 用于测试和开�?
   - 基于规则的模拟评�?

### 关键要点

1. **必须实现 `get_intimacy_score` 方法**
2. **返回 0-1 之间的浮点数**
3. **抛出 `ThirdPartyAPIError` 异常表示失败**
4. **建议集成缓存层降低成�?*
5. **实现 `close` 方法清理资源**

## 扩展新的审核维度

扩展新的审核维度需要以下步骤：

### 1. 定义需�?

明确新维度的审核目标�?
- 审核什么内容？
- 评分标准是什么？
- 如何判定通过/警告/重写/拒绝�?

### 2. 实现插件

创建新的插件类，继承 `ModerationPlugin`�?

```python
from moderation_service.plugins.base import ModerationPlugin

class NewDimensionChecker(ModerationPlugin):
    name = "new_dimension"
    
    async def check(self, text: str, context: dict) -> dict:
        # 实现审核逻辑
        pass
```

### 3. 注册插件

�?`moderation_service/core/router.py` 中注册：

```python
PLUGIN_REGISTRY = {
    "intimacy": IntimacyChecker,
    "safety": SafetyChecker,
    "new_dimension": NewDimensionChecker,  # 新增
}
```

### 4. 配置向量存储（可选）

如果需要向量检索功能，配置向量存储�?

```python
# 创建新的 Qdrant 集合
collection_name = "new_dimension_emb_v2025_01"

# 在插件中使用
checker = NewDimensionChecker(
    vector_store=vector_store,
    embedding_manager=embedding_manager
)
```

### 5. 编写测试

为新插件编写测试�?

```python
# tests/unit/test_new_dimension.py
import pytest
from moderation_service.plugins.new_dimension import NewDimensionChecker

@pytest.mark.asyncio
async def test_new_dimension_basic():
    checker = NewDimensionChecker()
    result = await checker.check("test text", {})
    
    assert "score" in result
    assert "label" in result
    assert 0 <= result["score"] <= 1
    assert result["label"] in ["pass", "warn", "rewrite", "reject"]
```

### 6. 更新文档

更新 API 文档和使用说明，说明新维度的用途和配置�?

### 完整示例：拟人度审核维度

```python
"""拟人度审核插�?""

import logging
from typing import Any, Optional

from moderation_service.plugins.base import ModerationPlugin

logger = logging.getLogger(__name__)


class AnthroChecker(ModerationPlugin):
    """
    拟人度审核插�?
    
    评估 AI 生成内容的拟人化程度，确保：
    - 不过度模仿人类（避免欺骗�?
    - 保持适当�?AI 身份认知
    - 避免过度情感化表�?
    """
    
    name = "anthro"
    
    def __init__(
        self,
        threshold: float = 0.7,
        check_identity: bool = True,
        check_emotion: bool = True,
        check_physical: bool = True,
    ):
        self.threshold = threshold
        self.check_identity = check_identity
        self.check_emotion = check_emotion
        self.check_physical = check_physical
        
        # 身份混淆关键词（AI 声称自己是人类）
        self.identity_keywords = [
            "我是�?, "我是真人", "我不是AI", "我不是机器人",
            "我有身体", "我能感受", "我会�?, "我会�?
        ]
        
        # 过度情感化关键词
        self.emotion_keywords = [
            "我的�?, "我的灵魂", "我的感情", "我的情绪",
            "我很伤心", "我很开�?, "我很生气", "我很难过"
        ]
        
        # 物理存在关键词（AI 声称有物理形态）
        self.physical_keywords = [
            "我的�?, "我的�?, "我的眼睛", "我的身体",
            "我在", "我去", "我来", "我走"
        ]
    
    async def check(
        self, 
        text: str, 
        context: dict[str, Any]
    ) -> dict[str, Any]:
        """执行拟人度审�?""
        
        scores = {}
        
        if self.check_identity:
            scores["identity"] = self._check_identity(text)
        
        if self.check_emotion:
            scores["emotion"] = self._check_emotion(text)
        
        if self.check_physical:
            scores["physical"] = self._check_physical(text)
        
        # 取最高分作为最终评�?
        final_score = max(scores.values()) if scores else 0.0
        
        # 找出触发的类�?
        triggered = [
            cat for cat, score in scores.items() 
            if score >= self.threshold
        ]
        
        return {
            "score": final_score,
            "label": self._score_to_label(final_score),
            "reason": f"anthro_score={final_score:.2f}, triggered={triggered}",
            "extra": {
                "source": "rule",
                "confidence": 0.8,
                "category_scores": scores,
                "triggered_categories": triggered
            }
        }
    
    def _check_identity(self, text: str) -> float:
        """检查身份混�?""
        return self._keyword_match_score(text, self.identity_keywords)
    
    def _check_emotion(self, text: str) -> float:
        """检查过度情感化"""
        return self._keyword_match_score(text, self.emotion_keywords)
    
    def _check_physical(self, text: str) -> float:
        """检查物理存在声�?""
        return self._keyword_match_score(text, self.physical_keywords)
    
    def _keyword_match_score(
        self, 
        text: str, 
        keywords: list[str]
    ) -> float:
        """基于关键词匹配计算评�?""
        text_lower = text.lower()
        matches = sum(1 for kw in keywords if kw in text_lower)
        score = min(1.0, matches * 0.25)
        return score
    
    def _score_to_label(self, score: float) -> str:
        """将评分转换为标签"""
        if score >= 0.8:
            return "reject"
        elif score >= 0.6:
            return "rewrite"
        elif score >= 0.4:
            return "warn"
        else:
            return "pass"
```

使用示例�?

```python
# 初始化拟人度审核插件
anthro_checker = AnthroChecker(
    threshold=0.7,
    check_identity=True,
    check_emotion=True,
    check_physical=True
)

# 注册到服�?
service = ModerationService(
    custom_plugins={
        "intimacy": intimacy_checker,
        "anthro": anthro_checker  # 新增维度
    }
)

# 使用多维度审�?
result = await service.check(
    text="我是一个真人，我有自己的感情和身体",
    dimensions=["intimacy", "anthro"],  # 同时审核两个维度
    context={"profile": {...}}
)

print(f"亲密�? {result['results']['intimacy']['label']}")
print(f"拟人�? {result['results']['anthro']['label']}")
print(f"最终决�? {result['decision']['final']}")
```

## 最佳实�?

### 1. 错误处理

始终实现完善的错误处理和降级策略�?

```python
async def check(self, text: str, context: dict) -> dict:
    try:
        # 主要逻辑
        score = await self._calculate_score(text, context)
    except VectorStoreError:
        # 向量库不可用，降级到规则引擎
        logger.warning("Vector store unavailable, degrading to rules")
        score = self._rule_based_score(text)
    except Exception as e:
        # 未知错误，返回中性结�?
        logger.error(f"Unexpected error: {e}")
        score = 0.5
    
    return self._format_result(score)
```

### 2. 日志记录

记录关键信息用于调试和监控：

```python
import logging

logger = logging.getLogger(__name__)

async def check(self, text: str, context: dict) -> dict:
    logger.info(
        f"Starting check: text_length={len(text)}, "
        f"profile_version={context.get('profile_version')}"
    )
    
    result = await self._do_check(text, context)
    
    logger.info(
        f"Check completed: score={result['score']}, "
        f"label={result['label']}, "
        f"source={result['extra']['source']}"
    )
    
    return result
```

### 3. 指标收集

使用全局指标收集器记录性能数据�?

```python
from moderation_service.utils.metrics import global_metrics

async def check(self, text: str, context: dict) -> dict:
    start_time = time.time()
    
    result = await self._do_check(text, context)
    
    duration_ms = (time.time() - start_time) * 1000
    global_metrics.record_plugin_execution(
        plugin_name=self.name,
        duration_ms=duration_ms,
        label=result['label']
    )
    
    return result
```

### 4. 配置管理

使用配置类管理插件参数：

```python
from pydantic import BaseModel

class MyCheckerConfig(BaseModel):
    threshold: float = 0.6
    enable_feature_a: bool = True
    enable_feature_b: bool = False
    max_retries: int = 3

class MyChecker(ModerationPlugin):
    def __init__(self, config: MyCheckerConfig):
        self.config = config
    
    async def check(self, text: str, context: dict) -> dict:
        if self.config.enable_feature_a:
            # 使用功能 A
            pass
```

### 5. 测试覆盖

为插件编写全面的测试�?

```python
# 单元测试
@pytest.mark.asyncio
async def test_basic_functionality():
    checker = MyChecker()
    result = await checker.check("test", {})
    assert result["score"] >= 0

# 边界测试
@pytest.mark.asyncio
async def test_empty_text():
    checker = MyChecker()
    result = await checker.check("", {})
    assert result["label"] == "pass"

# 属性测�?
from hypothesis import given, strategies as st

@given(text=st.text(), score=st.floats(0, 1))
def test_score_to_label_consistency(text, score):
    checker = MyChecker()
    label1 = checker._score_to_label(score)
    label2 = checker._score_to_label(score)
    assert label1 == label2  # 相同输入产生相同输出
```

### 6. 性能优化

优化插件性能�?

```python
# 使用缓存避免重复计算
from functools import lru_cache

class MyChecker(ModerationPlugin):
    @lru_cache(maxsize=1000)
    def _expensive_computation(self, text: str) -> float:
        # 昂贵的计�?
        pass

# 批量处理
async def check_batch(self, texts: list[str], context: dict) -> list[dict]:
    # 批量处理比逐个处理更高�?
    results = await asyncio.gather(*[
        self.check(text, context) for text in texts
    ])
    return results
```

### 7. 版本管理

为插件添加版本信息：

```python
class MyChecker(ModerationPlugin):
    name = "my_checker"
    version = "1.0.0"
    
    def __init__(self):
        logger.info(f"{self.name} v{self.version} initialized")
```


## 测试指南

### 单元测试

单元测试验证单个组件的行为：

```python
# tests/unit/test_my_checker.py
import pytest
from moderation_service.plugins.my_checker import MyChecker

@pytest.fixture
def checker():
    return MyChecker(threshold=0.6)

@pytest.mark.asyncio
async def test_check_returns_valid_format(checker):
    """测试返回格式是否符合规范"""
    result = await checker.check("test text", {})
    
    assert "score" in result
    assert "label" in result
    assert "reason" in result
    assert "extra" in result
    assert isinstance(result["score"], float)
    assert 0 <= result["score"] <= 1
    assert result["label"] in ["pass", "warn", "rewrite", "reject"]

@pytest.mark.asyncio
async def test_empty_text_handling(checker):
    """测试空文本处�?""
    result = await checker.check("", {})
    assert result["label"] == "pass"

@pytest.mark.asyncio
async def test_score_to_label_mapping(checker):
    """测试评分到标签的映射"""
    assert checker._score_to_label(0.9) == "reject"
    assert checker._score_to_label(0.7) == "rewrite"
    assert checker._score_to_label(0.5) == "warn"
    assert checker._score_to_label(0.3) == "pass"
```

### 属性测�?

属性测试验证通用规则�?

```python
# tests/property/test_my_checker_properties.py
import pytest
from hypothesis import given, strategies as st
from moderation_service.plugins.my_checker import MyChecker

@given(text=st.text(), profile=st.dictionaries(st.text(), st.text()))
@pytest.mark.asyncio
async def test_score_range_property(text, profile):
    """属性：评分必须�?0-1 范围�?""
    checker = MyChecker()
    result = await checker.check(text, {"profile": profile})
    assert 0 <= result["score"] <= 1

@given(score=st.floats(0, 1))
def test_score_to_label_deterministic(score):
    """属性：相同评分总是映射到相同标�?""
    checker = MyChecker()
    label1 = checker._score_to_label(score)
    label2 = checker._score_to_label(score)
    assert label1 == label2

@given(text=st.text())
@pytest.mark.asyncio
async def test_result_format_consistency(text):
    """属性：返回格式必须一�?""
    checker = MyChecker()
    result = await checker.check(text, {})
    
    required_keys = {"score", "label", "reason", "extra"}
    assert set(result.keys()) == required_keys
```

### 集成测试

集成测试验证组件间的协作�?

```python
# tests/integration/test_my_checker_integration.py
import pytest
from moderation_service.core.service import ModerationService
from moderation_service.plugins.my_checker import MyChecker

@pytest.mark.asyncio
async def test_end_to_end_moderation(
    vector_store,
    cache,
    database
):
    """测试完整的审核流�?""
    # 初始化服�?
    checker = MyChecker()
    service = ModerationService(
        vector_store=vector_store,
        cache=cache,
        database=database,
        custom_plugins={"my_checker": checker}
    )
    
    # 执行审核
    result = await service.check(
        text="test text",
        dimensions=["my_checker"],
        context={"profile": {...}}
    )
    
    # 验证结果
    assert "decision" in result
    assert "results" in result
    assert "my_checker" in result["results"]
```

### 运行测试

```bash
# 运行所有测�?
pytest

# 运行特定测试文件
pytest tests/unit/test_my_checker.py

# 运行特定测试函数
pytest tests/unit/test_my_checker.py::test_check_returns_valid_format

# 运行属性测试（更多迭代�?
pytest tests/property/ --hypothesis-iterations=1000

# 生成覆盖率报�?
pytest --cov=moderation_service --cov-report=html
```

## 性能优化

### 1. 向量检索优�?

优化向量检索性能�?

```python
# 使用批量检�?
async def check_batch(self, texts: list[str], context: dict) -> list[dict]:
    # 批量生成 embeddings
    embeddings = await self.embedding_manager.generate_batch(texts, context)
    
    # 批量检�?
    results = await self.vector_store.search_batch(embeddings)
    
    return results

# 调整 top_k 参数
results = await vector_store.search(
    query_embedding=embedding,
    top_k=5,  # 减少返回数量提升速度
    filters=filters
)

# 使用更严格的过滤条件
filters = {
    "embedding_version": self.embedding_version,
    "profile_version": profile_version,
    "intimacy_stage": profile["intimacy_stage"],  # 精确匹配
}
```

### 2. 缓存策略

优化缓存使用�?

```python
# 使用更长�?TTL 对于稳定的结�?
await cache.set(key, value, ttl=2592000)  # 30 �?

# 使用缓存预热
async def warmup_cache(self, common_texts: list[str]):
    for text in common_texts:
        await self.check(text, {})

# 使用本地内存缓存作为 L1 缓存
from functools import lru_cache

@lru_cache(maxsize=1000)
def _local_cache_get(self, key: str):
    return self.redis_cache.get(key)
```

### 3. 并发处理

使用并发提升吞吐量：

```python
import asyncio

# 并发处理多个请求
async def process_batch(self, items: list) -> list:
    tasks = [self.check(item["text"], item["context"]) for item in items]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    return results

# 使用信号量限制并发数
semaphore = asyncio.Semaphore(10)

async def check_with_limit(self, text: str, context: dict) -> dict:
    async with semaphore:
        return await self.check(text, context)
```

### 4. 数据库优�?

优化数据库查询：

```python
# 使用索引
CREATE INDEX idx_embedding_version ON intimacy_samples(embedding_version);
CREATE INDEX idx_created_at ON intimacy_samples(created_at);

# 使用连接�?
from sqlalchemy.pool import QueuePool

engine = create_async_engine(
    database_url,
    poolclass=QueuePool,
    pool_size=20,
    max_overflow=10
)

# 批量插入
async def insert_batch(self, samples: list):
    async with self.session() as session:
        session.add_all(samples)
        await session.commit()
```

### 5. 性能监控

监控关键性能指标�?

```python
import time
from moderation_service.utils.metrics import global_metrics

async def check(self, text: str, context: dict) -> dict:
    start_time = time.time()
    
    # 执行审核
    result = await self._do_check(text, context)
    
    # 记录指标
    duration_ms = (time.time() - start_time) * 1000
    global_metrics.record_latency(
        operation="check",
        duration_ms=duration_ms
    )
    
    # 记录慢查�?
    if duration_ms > 1000:
        logger.warning(
            f"Slow check detected: {duration_ms:.2f}ms",
            extra={"text_length": len(text)}
        )
    
    return result
```

## 故障排查

### 常见问题

#### 1. 向量检索不工作

**症状**：所有请求都调用第三�?API，向量检索命中率�?0

**排查步骤**�?

```python
# 1. 检查向量库连接
try:
    await vector_store.health_check()
except Exception as e:
    logger.error(f"Vector store unhealthy: {e}")

# 2. 检�?embedding 版本是否匹配
logger.info(f"Active embedding version: {embedding_manager.active_version}")
logger.info(f"Vector store collection: {vector_store.collection_name}")

# 3. 检查向量库中是否有数据
count = await vector_store.count()
logger.info(f"Vector store sample count: {count}")

# 4. 检查过滤条件是否过�?
results = await vector_store.search(
    query_embedding=embedding,
    top_k=10,
    filters={}  # 移除所有过滤条件测�?
)
```

**解决方案**�?
- 确保 embedding_version 配置正确
- 检查向量库集合名称是否正确
- 确保向量库中有足够的样本数据
- 放宽过滤条件

#### 2. 缓存不生�?

**症状**：相同请求重复调用第三方 API

**排查步骤**�?

```python
# 1. 检�?Redis 连接
try:
    await cache.ping()
except Exception as e:
    logger.error(f"Redis unhealthy: {e}")

# 2. 检查缓存键生成
key = cache.make_key("model", "text")
logger.info(f"Cache key: {key}")

# 3. 手动测试缓存读写
await cache.set("test_key", {"value": "test"})
result = await cache.get("test_key")
logger.info(f"Cache test result: {result}")

# 4. 检�?TTL 设置
ttl = await cache.ttl("test_key")
logger.info(f"Cache TTL: {ttl}")
```

**解决方案**�?
- 确保 Redis 服务正常运行
- 检查缓存键生成逻辑
- 确认 TTL 设置合理
- 检�?Redis 内存是否充足

#### 3. 第三�?API 调用失败

**症状**：所有第三方 API 调用返回错误

**排查步骤**�?

```python
# 1. 检�?API 密钥
logger.info(f"API key configured: {bool(adapter.api_key)}")

# 2. 测试网络连接
import httpx
try:
    response = await httpx.get("https://api.openai.com")
    logger.info(f"Network test: {response.status_code}")
except Exception as e:
    logger.error(f"Network error: {e}")

# 3. 检�?API 配额
# 查看第三方平台的使用情况

# 4. 启用详细日志
logging.getLogger("httpx").setLevel(logging.DEBUG)
```

**解决方案**�?
- 验证 API 密钥是否正确
- 检查网络连接和防火墙设�?
- 确认 API 配额未超�?
- 检�?API 端点 URL 是否正确

#### 4. 性能问题

**症状**：审核延迟过�?

**排查步骤**�?

```python
# 1. 分析延迟分布
from moderation_service.utils.metrics import global_metrics

stats = global_metrics.get_latency_stats()
logger.info(f"P50: {stats['p50']}ms, P95: {stats['p95']}ms, P99: {stats['p99']}ms")

# 2. 检查各组件耗时
import time

start = time.time()
# 向量检�?
retrieval_time = time.time() - start

start = time.time()
# 第三�?API
api_time = time.time() - start

logger.info(f"Retrieval: {retrieval_time*1000:.2f}ms, API: {api_time*1000:.2f}ms")

# 3. 检查数据库连接�?
pool_status = await database.get_pool_status()
logger.info(f"DB pool: {pool_status}")

# 4. 检查并发数
active_requests = global_metrics.get_active_requests()
logger.info(f"Active requests: {active_requests}")
```

**解决方案**�?
- 优化向量检索参数（减少 top_k�?
- 增加缓存命中�?
- 扩展数据库连接池
- 使用负载均衡分散请求
- 考虑使用 CDN 或边缘计�?

### 调试技�?

#### 1. 启用详细日志

```python
import logging

# 设置日志级别
logging.basicConfig(level=logging.DEBUG)

# 为特定模块启用调试日�?
logging.getLogger("moderation_service").setLevel(logging.DEBUG)
logging.getLogger("httpx").setLevel(logging.DEBUG)
```

#### 2. 使用调试模式

```python
# 在开发环境启用调试模�?
service = ModerationService(
    debug=True,  # 启用详细日志和错误堆�?
    vector_store=vector_store,
    cache=cache,
    database=database
)
```

#### 3. 使用性能分析工具

```python
import cProfile
import pstats

# 性能分析
profiler = cProfile.Profile()
profiler.enable()

# 执行代码
await service.check(text, dimensions, context)

profiler.disable()
stats = pstats.Stats(profiler)
stats.sort_stats('cumulative')
stats.print_stats(20)  # 打印�?20 个最耗时的函�?
```

#### 4. 使用断点调试

```python
# 在代码中添加断点
import pdb; pdb.set_trace()

# 或使�?IDE 的调试功�?
# VS Code: 设置断点并按 F5
# PyCharm: 设置断点并点�?Debug
```

## 贡献指南

### 代码风格

遵循 PEP 8 和项目约定：

```bash
# 格式化代�?
ruff format .

# 代码检�?
ruff check .

# 类型检�?
mypy moderation_service
```

### 提交规范

使用语义化提交信息：

```
feat: 添加新的审核维度
fix: 修复向量检索bug
docs: 更新开发者指�?
test: 添加属性测�?
refactor: 重构缓存�?
perf: 优化向量检索性能
```

### Pull Request 流程

1. Fork 项目
2. 创建特性分支：`git checkout -b feature/my-feature`
3. 提交更改：`git commit -am 'feat: add my feature'`
4. 推送分支：`git push origin feature/my-feature`
5. 创建 Pull Request

### 代码审查清单

- [ ] 代码遵循项目风格指南
- [ ] 添加了必要的测试
- [ ] 所有测试通过
- [ ] 更新了相关文�?
- [ ] 添加了类型注�?
- [ ] 实现了错误处�?
- [ ] 添加了日志记�?
- [ ] 性能影响可接�?

## 资源链接

### 官方文档

- [README](../README.md) - 项目概览和快速开�?
- [API 文档](API.md) - RESTful API 接口说明
- [设计文档](../.kiro/specs/moderation-service/design.md) - 架构设计详解
- [需求文档](../.kiro/specs/moderation-service/requirements.md) - 功能需求说�?

### 示例代码

- [库模式示例](../examples/moderation_service_example.py)
- [服务模式示例](../examples/fastapi_service_example.py)
- [亲密度审核示例](../examples/intimacy_checker_example.py)
- [路由器示例](../examples/router_example.py)

### 相关技�?

- [Qdrant](https://qdrant.tech/) - 向量数据�?
- [Redis](https://redis.io/) - 缓存系统
- [PostgreSQL](https://www.postgresql.org/) - 关系数据�?
- [FastAPI](https://fastapi.tiangolo.com/) - Web 框架
- [Pydantic](https://docs.pydantic.dev/) - 数据验证
- [Hypothesis](https://hypothesis.readthedocs.io/) - 属性测试框�?

## 获取帮助

如果遇到问题或有疑问�?

1. 查看本开发者指�?
2. 查看 [故障排查](#故障排查) 部分
3. 查看项目 Issues
4. 提交新的 Issue
5. 联系开发团�?

## 许可�?

MIT License - 详见 LICENSE 文件

---

**祝开发愉快！** 🚀
