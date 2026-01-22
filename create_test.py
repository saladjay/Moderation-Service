#!/usr/bin/env python
"""Script to create the monitoring accuracy test file"""

content = '''"""监控指标准确性集成测试

测试指标收集的准确性，确保监控数据正确反映系统行为。

验证需求：10.2, 10.3, 10.4
- 10.2: 记录向量检索的命中率和相似度分布
- 10.3: 记录第三方 API 调用次数和响应时间
- 10.4: 记录缓存命中率
"""

import pytest
import asyncio
from unittest.mock import AsyncMock

from moderation_service.plugins.intimacy import IntimacyChecker
from moderation_service.infrastructure.vector_store import VectorStore
from moderation_service.infrastructure.cache import CacheLayer
from moderation_service.infrastructure.adapters import ThirdPartyAdapter
from moderation_service.core.profile import EmbeddingManager, ProfileSummaryBuilder
from moderation_service.utils.metrics import global_metrics


class MockEmbedFunction:
    def __init__(self, vector_size: int = 1536):
        self.vector_size = vector_size
        self._cache = {}
    
    async def __call__(self, text: str) -> list[float]:
        if text in self._cache:
            return self._cache[text]
        
        vector = []
        for i in range(self.vector_size):
            seed = hash(text[:min(10, len(text))]) % 1000
            value = ((seed + i * 7) % 100) / 100.0 - 0.5
            vector.append(value)
        
        magnitude = sum(v * v for v in vector) ** 0.5
        if magnitude > 0:
            vector = [v / magnitude for v in vector]
        
        self._cache[text] = vector
        return vector


@pytest.fixture
def mock_vector_store():
    store = AsyncMock(spec=VectorStore)
    store._storage = []
    
    async def mock_search(query_embedding, top_k, filters=None):
        results = []
        for item in store._storage:
            similarity = sum(a * b for a, b in zip(query_embedding, item["embedding"]))
            similarity = max(0.0, min(1.0, similarity))
            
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
        
        results.sort(key=lambda x: x["similarity"], reverse=True)
        return results[:top_k]
    
    async def mock_insert(embedding, metadata):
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
    cache = AsyncMock(spec=CacheLayer)
    cache._storage = {}
    
    def mock_make_key(model, text):
        import hashlib
        normalized = text.strip().lower()
        raw = f"{model}:{normalized}"
        return hashlib.sha256(raw.encode()).hexdigest()
    
    async def mock_get(key):
        return cache._storage.get(key)
    
    async def mock_set(key, value, ttl=604800):
        cache._storage[key] = value
    
    cache.make_key = mock_make_key
    cache.get = mock_get
    cache.set = mock_set
    
    return cache


@pytest.fixture
def mock_third_party_adapter():
    adapter = AsyncMock(spec=ThirdPartyAdapter)
    adapter.provider = "test_provider"
    adapter.model_version = "v1.0"
    adapter._call_count = 0
    
    async def mock_get_score(text, context):
        adapter._call_count += 1
        await asyncio.sleep(0.01)
        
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
    embed_fn = MockEmbedFunction(vector_size=1536)
    profile_builder = ProfileSummaryBuilder()
    return EmbeddingManager(
        embed_fn=embed_fn,
        active_version="v2025_01",
        profile_builder=profile_builder
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_vector_retrieval_metrics_accuracy(
    mock_vector_store,
    mock_cache,
    embedding_manager
):
    """测试向量检索指标收集的准确性
    
    验证需求：10.2 - 记录向量检索的命中率和相似度分布
    """
    global_metrics.reset()
    
    checker = IntimacyChecker(
        threshold=0.6,
        retrieval_threshold=0.95,
        vector_store=mock_vector_store,
        cache=mock_cache,
        embedding_manager=embedding_manager,
        embedding_version="v2025_01"
    )
    
    context = {
        "profile": {
            "age": 25,
            "gender": "female",
            "persona": "温柔体贴",
            "intimacy_stage": 1
        },
        "profile_version": "v1.0"
    }
    
    result1 = await checker.check("今天天气不错", context)
    
    snapshot = global_metrics.get_snapshot()
    assert snapshot.vector_retrieval_attempts >= 1
    initial_attempts = snapshot.vector_retrieval_attempts
    initial_hits = snapshot.vector_retrieval_hits
    
    embed_result = await embedding_manager.generate_joint_embedding(
        text="今天天气不错",
        raw_profile=context["profile"],
        profile_version=context["profile_version"]
    )
    
    await mock_vector_store.insert(
        embedding=embed_result["embedding"],
        metadata={
            "text": "今天天气不错",
            "profile_version": "v1.0",
            "raw_profile": context["profile"],
            "profile_summary": embed_result["profile_summary"],
            "result": {
                "score": 0.2,
                "label": "pass",
                "confidence": 0.9,
                "source": "computed"
            },
            "embedding_version": "v2025_01"
        }
    )
    
    result2 = await checker.check("今天天气不错", context)
    
    snapshot = global_metrics.get_snapshot()
    assert snapshot.vector_retrieval_attempts >= initial_attempts + 1
    assert snapshot.vector_retrieval_hits >= initial_hits + 1
    
    assert result2["extra"]["source"] == "retrieval"
    assert "similarity" in result2["extra"]
    assert result2["extra"]["similarity"] >= 0.95


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cache_metrics_accuracy(
    mock_vector_store,
    mock_cache,
    mock_third_party_adapter,
    embedding_manager
):
    """测试缓存指标收集的准确性
    
    验证需求：10.4 - 记录缓存命中率
    """
    global_metrics.reset()
    
    checker = IntimacyChecker(
        threshold=0.6,
        retrieval_threshold=0.95,
        vector_store=mock_vector_store,
        cache=mock_cache,
        third_party_adapter=mock_third_party_adapter,
        embedding_manager=embedding_manager,
        embedding_version="v2025_01"
    )
    
    context = {
        "profile": {
            "age": 25,
            "gender": "female",
            "persona": "温柔体贴",
            "intimacy_stage": 1
        },
        "profile_version": "v1.0"
    }
    
    result1 = await checker.check("短文本", context)
    
    snapshot = global_metrics.get_snapshot()
    initial_cache_attempts = snapshot.cache_attempts
    initial_cache_hits = snapshot.cache_hits
    
    result2 = await checker.check("短文本", context)
    
    snapshot = global_metrics.get_snapshot()
    assert snapshot.cache_attempts > initial_cache_attempts
    assert snapshot.cache_hits > initial_cache_hits
    
    assert snapshot.cache_hit_rate > 0


@pytest.mark.integration
@pytest.mark.asyncio
async def test_third_party_api_metrics_accuracy(
    mock_vector_store,
    mock_cache,
    mock_third_party_adapter,
    embedding_manager
):
    """测试第三方 API 调用指标收集的准确性
    
    验证需求：10.3 - 记录第三方 API 调用次数和响应时间
    """
    global_metrics.reset()
    
    checker = IntimacyChecker(
        threshold=0.6,
        retrieval_threshold=0.95,
        vector_store=mock_vector_store,
        cache=mock_cache,
        third_party_adapter=mock_third_party_adapter,
        embedding_manager=embedding_manager,
        embedding_version="v2025_01"
    )
    
    context = {
        "profile": {
            "age": 25,
            "gender": "female",
            "persona": "温柔体贴",
            "intimacy_stage": 1
        },
        "profile_version": "v1.0"
    }
    
    texts = ["文本1", "文本2", "文本3"]
    
    for text in texts:
        await checker.check(text, context)
    
    snapshot = global_metrics.get_snapshot()
    assert snapshot.third_party_calls >= 3
    assert snapshot.third_party_successes >= 3
    assert snapshot.third_party_success_rate > 0
    
    assert snapshot.avg_third_party_duration_ms >= 10.0
    
    assert mock_third_party_adapter._call_count >= 3


@pytest.mark.integration
@pytest.mark.asyncio
async def test_metrics_summary_generation(
    mock_vector_store,
    mock_cache,
    mock_third_party_adapter,
    embedding_manager
):
    """测试指标摘要生成的准确性
    
    验证需求：10.2, 10.3, 10.4
    """
    global_metrics.reset()
    
    checker = IntimacyChecker(
        threshold=0.6,
        retrieval_threshold=0.95,
        vector_store=mock_vector_store,
        cache=mock_cache,
        third_party_adapter=mock_third_party_adapter,
        embedding_manager=embedding_manager,
        embedding_version="v2025_01"
    )
    
    context = {
        "profile": {
            "age": 25,
            "gender": "female",
            "persona": "温柔体贴",
            "intimacy_stage": 1
        },
        "profile_version": "v1.0"
    }
    
    await checker.check("测试文本A", context)
    await checker.check("测试文本B", context)
    
    summary = global_metrics.get_summary()
    
    assert "timestamp" in summary
    assert "total_requests" in summary
    assert "vector_retrieval" in summary
    assert "cache" in summary
    assert "third_party" in summary
    assert "decisions" in summary
    assert "performance" in summary
    assert "uptime_seconds" in summary
    assert "requests_per_second" in summary
    
    assert "attempts" in summary["vector_retrieval"]
    assert "hits" in summary["vector_retrieval"]
    assert "hit_rate" in summary["vector_retrieval"]
    assert "avg_similarity" in summary["vector_retrieval"]
    assert "avg_duration_ms" in summary["vector_retrieval"]
    
    assert "attempts" in summary["cache"]
    assert "hits" in summary["cache"]
    assert "hit_rate" in summary["cache"]
    
    assert "calls" in summary["third_party"]
    assert "successes" in summary["third_party"]
    assert "failures" in summary["third_party"]
    assert "success_rate" in summary["third_party"]
    assert "avg_duration_ms" in summary["third_party"]
    
    assert 0 <= summary["vector_retrieval"]["hit_rate"] <= 1
    assert 0 <= summary["cache"]["hit_rate"] <= 1
    assert 0 <= summary["third_party"]["success_rate"] <= 1


@pytest.mark.integration
@pytest.mark.asyncio
async def test_metrics_accuracy_with_vector_hit(
    mock_vector_store,
    mock_cache,
    embedding_manager
):
    """测试向量命中时的指标准确性
    
    验证需求：10.2 - 记录向量检索的命中率和相似度分布
    """
    global_metrics.reset()
    
    context = {
        "profile": {
            "age": 25,
            "gender": "female",
            "persona": "温柔体贴",
            "intimacy_stage": 1
        },
        "profile_version": "v1.0"
    }
    
    embed_result = await embedding_manager.generate_joint_embedding(
        text="今天天气很好",
        raw_profile=context["profile"],
        profile_version=context["profile_version"]
    )
    
    await mock_vector_store.insert(
        embedding=embed_result["embedding"],
        metadata={
            "text": "今天天气很好",
            "profile_version": "v1.0",
            "raw_profile": context["profile"],
            "profile_summary": embed_result["profile_summary"],
            "result": {
                "score": 0.2,
                "label": "pass",
                "confidence": 0.9,
                "source": "computed"
            },
            "embedding_version": "v2025_01"
        }
    )
    
    checker = IntimacyChecker(
        threshold=0.6,
        retrieval_threshold=0.95,
        vector_store=mock_vector_store,
        cache=mock_cache,
        embedding_manager=embedding_manager,
        embedding_version="v2025_01"
    )
    
    result = await checker.check("今天天气很好", context)
    
    assert result["extra"]["source"] == "retrieval"
    
    snapshot = global_metrics.get_snapshot()
    assert snapshot.vector_retrieval_hits >= 1
    
    assert snapshot.avg_vector_similarity >= 0.95
'''

with open('tests/integration/test_monitoring_accuracy.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("Test file created successfully!")
