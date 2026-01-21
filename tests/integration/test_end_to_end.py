"""端到端集成测试

测试完整的审核流程，包括：
- 向量检索复用
- 缓存机制
- 多组件集成

验证需求：3.1, 3.4, 7.2, 7.4
"""

import pytest
from unittest.mock import AsyncMock, MagicMock

from moderation_service.core.service import ModerationService
from moderation_service.plugins.intimacy import IntimacyChecker
from moderation_service.infrastructure.vector_store import VectorStore
from moderation_service.infrastructure.cache import CacheLayer
from moderation_service.infrastructure.adapters import ThirdPartyAdapter
from moderation_service.core.profile import EmbeddingManager, ProfileSummaryBuilder


class MockEmbedFunction:
    """模拟 embedding 生成函数"""
    
    def __init__(self, vector_size: int = 1536):
        self.vector_size = vector_size
        self._cache = {}
    
    async def __call__(self, text: str) -> list[float]:
        """生成确定性向量"""
        if text in self._cache:
            return self._cache[text]
        
        # 基于文本内容生成向量
        vector = []
        for i in range(self.vector_size):
            seed = hash(text[:min(10, len(text))]) % 1000
            value = ((seed + i * 7) % 100) / 100.0 - 0.5
            vector.append(value)
        
        # 归一化
        magnitude = sum(v * v for v in vector) ** 0.5
        if magnitude > 0:
            vector = [v / magnitude for v in vector]
        
        self._cache[text] = vector
        return vector


@pytest.fixture
def mock_vector_store():
    """创建 mock 向量存储"""
    store = AsyncMock(spec=VectorStore)
    store._storage = []  # 内部存储
    
    async def mock_search(embedding, top_k, filters=None):
        """模拟向量检索"""
        results = []
        for item in store._storage:
            # 简单的相似度计算（点积）
            similarity = sum(a * b for a, b in zip(embedding, item["embedding"]))
            similarity = max(0.0, min(1.0, similarity))
            
            # 应用过滤器
            if filters:
                if "embedding_version" in filters:
                    if item.get("embedding_version") != filters["embedding_version"]:
                        continue
            
            results.append({
                "id": item["id"],
                "similarity": similarity,
                "text": item["text"],
                "profile_version": item["profile_version"],
                "raw_profile": item["raw_profile"],
                "profile_summary": item["profile_summary"],
                "result": item["result"],
                "embedding_version": item["embedding_version"],
                "metadata": item.get("metadata", {})
            })
        
        # 按相似度排序
        results.sort(key=lambda x: x["similarity"], reverse=True)
        return results[:top_k]
    
    async def mock_insert(embedding, metadata):
        """模拟向量插入"""
        item_id = f"sample-{len(store._storage)}"
        store._storage.append({
            "id": item_id,
            "embedding": embedding,
            **metadata
        })
        return item_id
    
    store.search = mock_search
    store.insert = mock_insert
    
    return store


@pytest.fixture
def mock_cache():
    """创建 mock 缓存层"""
    cache = AsyncMock(spec=CacheLayer)
    cache._storage = {}  # 内部存储
    
    def mock_make_key(model, text):
        """生成缓存键"""
        import hashlib
        normalized = text.strip().lower()
        raw = f"{model}:{normalized}"
        return hashlib.sha256(raw.encode()).hexdigest()
    
    async def mock_get(key):
        """获取缓存"""
        return cache._storage.get(key)
    
    async def mock_set(key, value, ttl=604800):
        """设置缓存"""
        cache._storage[key] = value
    
    cache.make_key = mock_make_key
    cache.get = mock_get
    cache.set = mock_set
    
    return cache


@pytest.fixture
def mock_third_party_adapter():
    """创建 mock 第三方适配器"""
    adapter = AsyncMock(spec=ThirdPartyAdapter)
    adapter.provider = "test_provider"
    adapter.model_version = "v1.0"
    
    async def mock_get_score(text, context):
        """模拟第三方 API 调用"""
        # 基于文本长度返回不同的分数
        if len(text) < 10:
            return 0.2
        elif len(text) < 20:
            return 0.5
        else:
            return 0.8
    
    adapter.get_intimacy_score = mock_get_score
    
    return adapter


@pytest.fixture
def embedding_manager():
    """创建 embedding 管理器"""
    embed_fn = MockEmbedFunction(vector_size=1536)
    profile_builder = ProfileSummaryBuilder()
    return EmbeddingManager(
        embed_fn=embed_fn,
        active_version="v2025_01",
        profile_builder=profile_builder
    )


@pytest.fixture
def mock_vector_store():
    """创建 mock 向量存储"""
    store = AsyncMock(spec=VectorStore)
    store._storage = []  # 内部存储
    
    async def mock_search(embedding, top_k, filters=None):
        """模拟向量检索"""
        results = []
        for item in store._storage:
            # 简单的相似度计算（点积）
            similarity = sum(a * b for a, b in zip(embedding, item["embedding"]))
            similarity = max(0.0, min(1.0, similarity))
            
            # 应用过滤器
            if filters:
                if "embedding_version" in filters:
                    if item.get("embedding_version") != filters["embedding_version"]:
                        continue
            
            results.append({
                "id": item["id"],
                "similarity": similarity,
                "text": item["text"],
                "profile_version": item["profile_version"],
                "raw_profile": item["raw_profile"],
                "profile_summary": item["profile_summary"],
                "result": item["result"],
                "embedding_version": item["embedding_version"],
                "metadata": item.get("metadata", {})
            })
        
        # 按相似度排序
        results.sort(key=lambda x: x["similarity"], reverse=True)
        return results[:top_k]
    
    async def mock_insert(embedding, metadata):
        """模拟向量插入"""
        item_id = f"sample-{len(store._storage)}"
        store._storage.append({
            "id": item_id,
            "embedding": embedding,
            **metadata
        })
        return item_id
    
    store.search = mock_search
    store.insert = mock_insert
    
    return store


@pytest.fixture
def mock_cache():
    """创建 mock 缓存层"""
    cache = AsyncMock(spec=CacheLayer)
    cache._storage = {}  # 内部存储
    
    def mock_make_key(model, text):
        """生成缓存键"""
        import hashlib
        normalized = text.strip().lower()
        raw = f"{model}:{normalized}"
        return hashlib.sha256(raw.encode()).hexdigest()
    
    async def mock_get(key):
        """获取缓存"""
        return cache._storage.get(key)
    
    async def mock_set(key, value, ttl=604800):
        """设置缓存"""
        cache._storage[key] = value
    
    cache.make_key = mock_make_key
    cache.get = mock_get
    cache.set = mock_set
    
    return cache


@pytest.fixture
def mock_third_party_adapter():
    """创建 mock 第三方适配器"""
    adapter = AsyncMock(spec=ThirdPartyAdapter)
    adapter.provider = "test_provider"
    adapter.model_version = "v1.0"
    
    async def mock_get_score(text, context):
        """模拟第三方 API 调用"""
        # 基于文本长度返回不同的分数
        if len(text) < 10:
            return 0.2
        elif len(text) < 20:
            return 0.5
        else:
            return 0.8
    
    adapter.get_intimacy_score = mock_get_score
    
    return adapter


@pytest.fixture
def embedding_manager():
    """创建 embedding 管理器"""
    embed_fn = MockEmbedFunction(vector_size=1536)
    profile_builder = ProfileSummaryBuilder()
    return EmbeddingManager(
        embed_fn=embed_fn,
        active_version="v2025_01",
        profile_builder=profile_builder
    )



@pytest.fixture
def mock_vector_store():
    """创建 mock 向量存储"""
    store = AsyncMock(spec=VectorStore)
    store.search = AsyncMock(return_value=[])
    store.insert = AsyncMock(return_value="mock-id")
    return store


@pytest.fixture
def mock_cache():
    """创建 mock 缓存层"""
    cache = AsyncMock(spec=CacheLayer)
    cache.make_key = MagicMock(return_value="mock-cache-key")
    cache.get = AsyncMock(return_value=None)
    cache.set = AsyncMock()
    return cache


@pytest.fixture
def mock_third_party_adapter():
    """创建 mock 第三方适配器"""
    adapter = AsyncMock(spec=ThirdPartyAdapter)
    adapter.get_intimacy_score = AsyncMock(return_value=0.5)
    adapter.provider = "mock_provider"
    adapter.model_version = "v1.0"
    return adapter


@pytest.fixture
def embedding_manager():
    """创建 embedding 管理器"""
    embed_fn = MockEmbedFunction(vector_size=1536)
    profile_builder = ProfileSummaryBuilder()
    return EmbeddingManager(
        embed_fn=embed_fn,
        active_version="v2025_01",
        profile_builder=profile_builder
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_complete_moderation_workflow_basic(
    mock_vector_store,
    mock_cache,
    embedding_manager
):
    """测试完整的审核流程 - 基础场景
    
    验证需求：3.1, 3.4
    - 3.1: 在向量库中检索相似的历史样本
    - 3.4: 检索到相似度高于阈值的历史样本时直接复用
    
    场景：首次审核，向量库为空，使用规则引擎计算
    """
    # 配置插件
    plugin_config = {
        "intimacy": {
            "threshold": 0.6,
            "retrieval_threshold": 0.95,
            "vector_store": mock_vector_store,
            "cache": mock_cache,
            "embedding_manager": embedding_manager,
            "embedding_version": "v2025_01",
        }
    }
    
    # 创建服务
    service = ModerationService(
        plugin_config=plugin_config,
        default_dimensions=["intimacy"]
    )
    
    # 执行审核
    result = await service.check(
        text="今天天气不错，适合出去走走",
        context={
            "profile": {
                "age": 25,
                "gender": "female",
                "persona": "温柔体贴",
                "intimacy_stage": 1
            },
            "profile_version": "v1.0"
        }
    )
    
    # 验证响应结构
    assert "decision" in result
    assert "results" in result
    assert "metadata" in result
    
    # 验证决策
    assert result["decision"]["final"] in ["pass", "warn", "rewrite", "reject"]
    
    # 验证结果
    assert "intimacy" in result["results"]
    intimacy_result = result["results"]["intimacy"]
    assert "score" in intimacy_result
    assert "label" in intimacy_result
    assert "reason" in intimacy_result
    assert "extra" in intimacy_result
    
    # 验证评分范围
    assert 0 <= intimacy_result["score"] <= 1
    
    # 验证元数据
    assert result["metadata"]["dimensions"] == ["intimacy"]
    assert "duration_ms" in result["metadata"]
    
    # 验证调用了向量检索
    mock_vector_store.search.assert_called_once()
    
    # 验证存储了新样本（因为向量库为空）
    mock_vector_store.insert.assert_called_once()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_vector_retrieval_reuse(
    mock_vector_store,
    mock_cache,
    embedding_manager
):
    """测试向量检索复用机制
    
    验证需求：3.1, 3.4
    - 3.1: 在向量库中检索相似的历史样本
    - 3.4: 检索到相似度高于阈值的历史样本时直接复用
    
    场景：向量库中存在高相似度样本，直接复用结果
    """
    # 模拟向量库返回高相似度样本
    mock_vector_store.search.return_value = [
        {
            "id": "existing-sample-123",
            "similarity": 0.97,  # 高于阈值 0.95
            "text": "今天天气很好",
            "profile_version": "v1.0",
            "raw_profile": {
                "age": 25,
                "gender": "female",
                "persona": "温柔体贴",
                "intimacy_stage": 1
            },
            "profile_summary": "年龄:25\n性别:female\n人设:温柔体贴\n亲密阶段:1",
            "result": {
                "score": 0.2,
                "label": "pass",
                "confidence": 0.9,
                "source": "computed"
            },
            "embedding_version": "v2025_01",
            "metadata": {}
        }
    ]
    
    # 配置插件
    plugin_config = {
        "intimacy": {
            "threshold": 0.6,
            "retrieval_threshold": 0.95,
            "vector_store": mock_vector_store,
            "cache": mock_cache,
            "embedding_manager": embedding_manager,
            "embedding_version": "v2025_01",
        }
    }
    
    # 创建服务
    service = ModerationService(
        plugin_config=plugin_config,
        default_dimensions=["intimacy"]
    )
    
    # 执行审核
    result = await service.check(
        text="今天天气不错",
        context={
            "profile": {
                "age": 25,
                "gender": "female",
                "persona": "温柔体贴",
                "intimacy_stage": 1
            },
            "profile_version": "v1.0"
        }
    )
    
    # 验证结果来自检索
    intimacy_result = result["results"]["intimacy"]
    assert intimacy_result["extra"]["source"] == "retrieval"
    assert intimacy_result["score"] == 0.2
    assert intimacy_result["label"] == "pass"
    assert "similarity" in intimacy_result["extra"]
    assert intimacy_result["extra"]["similarity"] == 0.97
    
    # 验证调用了向量检索
    mock_vector_store.search.assert_called_once()
    
    # 验证没有存储新样本（因为复用了历史结果）
    mock_vector_store.insert.assert_not_called()


