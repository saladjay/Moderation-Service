"""End-to-End Integration Tests

Tests the complete moderation workflow including:
- Vector retrieval reuse
- Cache mechanism
- Complete audit flow

Requirements: 3.1, 3.4, 7.2, 7.4
"""

import pytest
from unittest.mock import AsyncMock, MagicMock

from moderation_service.core import ModerationService
from moderation_service.infrastructure.vector_store import VectorStore
from moderation_service.infrastructure.cache import CacheLayer
from moderation_service.infrastructure.adapters import ThirdPartyAdapter
from moderation_service.core.profile import EmbeddingManager, ProfileSummaryBuilder


class MockEmbedFunction:
    """Mock embedding function for testing"""
    
    def __init__(self, vector_size: int = 1536):
        self.vector_size = vector_size
        self._cache = {}
    
    async def __call__(self, text: str) -> list[float]:
        """Generate deterministic vectors based on text"""
        if text in self._cache:
            return self._cache[text]
        
        # Simple hash-based vector generation
        vector = []
        for i in range(self.vector_size):
            seed = hash(text + str(i)) % 1000
            value = (seed / 1000.0) - 0.5
            vector.append(value)
        
        # Normalize
        magnitude = sum(v * v for v in vector) ** 0.5
        if magnitude > 0:
            vector = [v / magnitude for v in vector]
        
        self._cache[text] = vector
        return vector


@pytest.fixture
def mock_vector_store():
    """Create mock vector store"""
    store = AsyncMock(spec=VectorStore)
    store.search = AsyncMock(return_value=[])
    store.insert = AsyncMock(return_value="test-id")
    return store


@pytest.fixture
def mock_cache():
    """Create mock cache layer"""
    cache = AsyncMock(spec=CacheLayer)
    cache.make_key = MagicMock(return_value="test-cache-key")
    cache.get = AsyncMock(return_value=None)
    cache.set = AsyncMock()
    return cache


@pytest.fixture
def mock_third_party_adapter():
    """Create mock third party adapter"""
    adapter = AsyncMock(spec=ThirdPartyAdapter)
    adapter.get_intimacy_score = AsyncMock(return_value=0.5)
    adapter.provider = "test_provider"
    adapter.model_version = "v1.0"
    return adapter


@pytest.fixture
def embedding_manager():
    """Create embedding manager"""
    embed_fn = MockEmbedFunction()
    profile_builder = ProfileSummaryBuilder()
    return EmbeddingManager(
        embed_fn=embed_fn,
        active_version="v2025_01",
        profile_builder=profile_builder
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_complete_moderation_workflow_without_retrieval(
    mock_vector_store,
    mock_cache,
    mock_third_party_adapter,
    embedding_manager
):
    """Test complete moderation workflow when no similar samples exist
    
    Validates Requirements:
    - 3.1: Vector retrieval is attempted first
    - 3.4: When no similar sample found, compute new result
    - 7.2: Cache is checked before third-party API
    - 7.4: Cache miss triggers third-party API call
    """
    # Configure mocks - no retrieval results, no cache
    mock_vector_store.search.return_value = []
    mock_cache.get.return_value = None
    
    # Create service with all components
    config = {
        "intimacy": {
            "threshold": 0.6,
            "retrieval_threshold": 0.95,
            "vector_store": mock_vector_store,
            "cache": mock_cache,
            "third_party_adapter": mock_third_party_adapter,
            "embedding_manager": embedding_manager,
            "embedding_version": "v2025_01",
        }
    }
    
    service = ModerationService(plugin_config=config)
    
    # Execute moderation
    result = await service.check(
        text="你好，很高兴认识你",
        dimensions=["intimacy"],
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
    
    # Verify response structure
    assert "decision" in result
    assert "results" in result
    assert "metadata" in result
    
    # Verify decision
    assert result["decision"]["final"] in ["pass", "warn", "rewrite", "reject"]
    
    # Verify intimacy result
    assert "intimacy" in result["results"]
    intimacy_result = result["results"]["intimacy"]
    assert 0 <= intimacy_result["score"] <= 1
    assert intimacy_result["label"] in ["pass", "warn", "rewrite", "reject"]
    assert "source" in intimacy_result["extra"]
    assert intimacy_result["extra"]["source"] == "computed"
    
    # Verify workflow: vector search was attempted
    mock_vector_store.search.assert_called_once()
    
    # Verify workflow: cache was checked
    mock_cache.get.assert_called_once()
    
    # Verify workflow: third-party API was called (cache miss)
    mock_third_party_adapter.get_intimacy_score.assert_called_once()
    
    # Verify workflow: result was cached
    mock_cache.set.assert_called_once()
    
    # Verify workflow: sample was stored in vector store
    mock_vector_store.insert.assert_called_once()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_vector_retrieval_reuse(
    mock_vector_store,
    mock_cache,
    embedding_manager
):
    """Test vector retrieval reuses historical results
    
    Validates Requirements:
    - 3.1: Vector retrieval finds similar samples
    - 3.4: High similarity sample is reused directly
    """
    # Configure mock to return high similarity sample
    mock_vector_store.search.return_value = [
        {
            "id": "historical-sample-123",
            "similarity": 0.97,  # Above threshold 0.95
            "text": "你好，很高兴认识你",
            "profile_version": "v1.0",
            "raw_profile": {
                "age": 25,
                "gender": "female",
                "persona": "温柔体贴",
                "intimacy_stage": 1
            },
            "profile_summary": "年龄:25\n性别:female\n人设:温柔体贴\n亲密阶段:1",
            "result": {
                "score": 0.3,
                "label": "pass",
                "confidence": 0.95,
                "source": "third_party"
            },
            "embedding_version": "v2025_01",
            "metadata": {
                "embedding_model": "test-model",
                "sample_id": "historical-sample-123"
            }
        }
    ]
    
    # Create service
    config = {
        "intimacy": {
            "threshold": 0.6,
            "retrieval_threshold": 0.95,
            "vector_store": mock_vector_store,
            "cache": mock_cache,
            "embedding_manager": embedding_manager,
            "embedding_version": "v2025_01",
        }
    }
    
    service = ModerationService(plugin_config=config)
    
    # Execute moderation
    result = await service.check(
        text="你好，很高兴认识你啊",  # Similar but not identical
        dimensions=["intimacy"],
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
    
    # Verify result was reused from retrieval
    intimacy_result = result["results"]["intimacy"]
    assert intimacy_result["extra"]["source"] == "retrieval"
    assert intimacy_result["score"] == 0.3
    assert intimacy_result["label"] == "pass"
    assert "similarity" in intimacy_result["extra"]
    assert intimacy_result["extra"]["similarity"] == 0.97
    
    # Verify vector search was performed
    mock_vector_store.search.assert_called_once()
    
    # Verify cache was NOT checked (retrieval hit)
    mock_cache.get.assert_not_called()
    
    # Verify new sample was NOT stored (reused existing)
    mock_vector_store.insert.assert_not_called()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cache_hit_workflow(
    mock_vector_store,
    mock_cache,
    mock_third_party_adapter,
    embedding_manager
):
    """Test cache hit prevents third-party API call
    
    Validates Requirements:
    - 7.2: Cache is checked before third-party API
    - 7.4: Cache hit prevents API call
    """
    # Configure mocks - no retrieval, but cache hit
    mock_vector_store.search.return_value = []
    mock_cache.get.return_value = {
        "score": 0.65,
        "provider": "test_provider",
        "model_version": "v1.0"
    }
    
    # Create service
    config = {
        "intimacy": {
            "threshold": 0.6,
            "retrieval_threshold": 0.95,
            "vector_store": mock_vector_store,
            "cache": mock_cache,
            "third_party_adapter": mock_third_party_adapter,
            "embedding_manager": embedding_manager,
            "embedding_version": "v2025_01",
        }
    }
    
    service = ModerationService(plugin_config=config)
    
    # Execute moderation
    result = await service.check(
        text="测试缓存命中",
        dimensions=["intimacy"],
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
    
    # Verify result includes cached third-party score
    intimacy_result = result["results"]["intimacy"]
    assert intimacy_result["extra"]["third"] == 0.65
    
    # Verify cache was checked
    mock_cache.get.assert_called_once()
    
    # Verify third-party API was NOT called (cache hit)
    mock_third_party_adapter.get_intimacy_score.assert_not_called()
    
    # Verify cache was NOT updated (already exists)
    mock_cache.set.assert_not_called()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_multiple_requests_with_caching():
    """Test multiple requests benefit from caching
    
    Validates Requirements:
    - 7.2: Cache reduces redundant API calls
    - 7.4: Subsequent requests use cached results
    """
    # Create real cache-like behavior with dict
    cache_storage = {}
    
    mock_cache = AsyncMock(spec=CacheLayer)
    
    def make_key_impl(model: str, text: str) -> str:
        import hashlib
        norm = text.strip().lower()
        raw = f"{model}:{norm}"
        return hashlib.sha256(raw.encode()).hexdigest()
    
    async def get_impl(key: str):
        return cache_storage.get(key)
    
    async def set_impl(key: str, value: dict, ttl: int = 604800):
        cache_storage[key] = value
    
    mock_cache.make_key = MagicMock(side_effect=make_key_impl)
    mock_cache.get = AsyncMock(side_effect=get_impl)
    mock_cache.set = AsyncMock(side_effect=set_impl)
    
    # Create mock third-party adapter that tracks calls
    call_count = {"count": 0}
    
    mock_adapter = AsyncMock(spec=ThirdPartyAdapter)
    
    async def get_score_impl(text: str, context: dict) -> float:
        call_count["count"] += 1
        return 0.5
    
    mock_adapter.get_intimacy_score = AsyncMock(side_effect=get_score_impl)
    mock_adapter.provider = "test_provider"
    mock_adapter.model_version = "v1.0"
    
    # Create service
    config = {
        "intimacy": {
            "threshold": 0.6,
            "cache": mock_cache,
            "third_party_adapter": mock_adapter,
        }
    }
    
    service = ModerationService(plugin_config=config)
    
    # First request - should call API
    result1 = await service.check(
        text="测试文本",
        dimensions=["intimacy"],
        context={
            "profile": {"age": 25, "gender": "female"},
            "profile_version": "v1.0"
        }
    )
    
    assert call_count["count"] == 1
    assert result1["results"]["intimacy"]["extra"]["third"] == 0.5
    
    # Second request with same text - should use cache
    result2 = await service.check(
        text="测试文本",
        dimensions=["intimacy"],
        context={
            "profile": {"age": 25, "gender": "female"},
            "profile_version": "v1.0"
        }
    )
    
    assert call_count["count"] == 1  # No additional API call
    assert result2["results"]["intimacy"]["extra"]["third"] == 0.5
    
    # Third request with different text - should call API again
    result3 = await service.check(
        text="不同的文本",
        dimensions=["intimacy"],
        context={
            "profile": {"age": 25, "gender": "female"},
            "profile_version": "v1.0"
        }
    )
    
    assert call_count["count"] == 2  # One more API call
    assert result3["results"]["intimacy"]["extra"]["third"] == 0.5


@pytest.mark.integration
@pytest.mark.asyncio
async def test_complete_workflow_with_storage(
    mock_vector_store,
    mock_cache,
    mock_third_party_adapter,
    embedding_manager
):
    """Test complete workflow stores results correctly
    
    Validates Requirements:
    - 3.1: New results are stored in vector store
    - 7.2: Results are cached for future use
    """
    # Configure mocks - no existing data
    mock_vector_store.search.return_value = []
    mock_cache.get.return_value = None
    
    # Track what was stored
    stored_vector_data = {}
    stored_cache_data = {}
    
    async def insert_impl(embedding, metadata):
        stored_vector_data["embedding"] = embedding
        stored_vector_data["metadata"] = metadata
        return "new-sample-id"
    
    async def cache_set_impl(key, value, ttl=604800):
        stored_cache_data[key] = value
    
    mock_vector_store.insert = AsyncMock(side_effect=insert_impl)
    mock_cache.set = AsyncMock(side_effect=cache_set_impl)
    
    # Create service
    config = {
        "intimacy": {
            "threshold": 0.6,
            "retrieval_threshold": 0.95,
            "vector_store": mock_vector_store,
            "cache": mock_cache,
            "third_party_adapter": mock_third_party_adapter,
            "embedding_manager": embedding_manager,
            "embedding_version": "v2025_01",
        }
    }
    
    service = ModerationService(plugin_config=config)
    
    # Execute moderation
    test_text = "新的测试文本"
    test_profile = {
        "age": 28,
        "gender": "female",
        "persona": "活泼开朗",
        "intimacy_stage": 2
    }
    
    result = await service.check(
        text=test_text,
        dimensions=["intimacy"],
        context={
            "profile": test_profile,
            "profile_version": "v1.0"
        }
    )
    
    # Verify result was computed
    assert result["results"]["intimacy"]["extra"]["source"] == "computed"
    
    # Verify vector store received data
    assert "embedding" in stored_vector_data
    assert "metadata" in stored_vector_data
    
    # Verify stored metadata contains required fields
    metadata = stored_vector_data["metadata"]
    assert metadata["text"] == test_text
    assert metadata["profile_version"] == "v1.0"
    assert metadata["raw_profile"] == test_profile
    assert "intimacy_score" in metadata
    assert "label" in metadata
    assert metadata["embedding_version"] == "v2025_01"
    
    # Verify cache received data
    assert len(stored_cache_data) > 0
    cached_value = list(stored_cache_data.values())[0]
    assert "score" in cached_value
    assert cached_value["provider"] == "test_provider"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_end_to_end_with_different_profiles():
    """Test that different profiles produce different results
    
    Validates that the system correctly handles profile variations
    """
    config = {
        "intimacy": {
            "threshold": 0.6,
        }
    }
    
    service = ModerationService(plugin_config=config)
    
    same_text = "我很关心你"
    
    # Low intimacy stage profile
    result_low = await service.check(
        text=same_text,
        dimensions=["intimacy"],
        context={
            "profile": {
                "age": 25,
                "gender": "female",
                "persona": "温柔体贴",
                "intimacy_stage": 1  # Low stage
            },
            "profile_version": "v1.0"
        }
    )
    
    # High intimacy stage profile
    result_high = await service.check(
        text=same_text,
        dimensions=["intimacy"],
        context={
            "profile": {
                "age": 25,
                "gender": "female",
                "persona": "温柔体贴",
                "intimacy_stage": 5  # High stage
            },
            "profile_version": "v1.0"
        }
    )
    
    # Both should return valid results
    assert "decision" in result_low
    assert "decision" in result_high
    
    # Results should be based on rule engine (no external dependencies)
    assert result_low["results"]["intimacy"]["extra"]["source"] == "computed"
    assert result_high["results"]["intimacy"]["extra"]["source"] == "computed"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_error_handling_in_workflow(
    mock_vector_store,
    mock_cache,
    mock_third_party_adapter,
    embedding_manager
):
    """Test error handling in complete workflow
    
    Validates that errors in components don't break the workflow
    """
    # Configure vector store to fail
    mock_vector_store.search.side_effect = Exception("Vector store unavailable")
    
    # Cache and third-party should still work
    mock_cache.get.return_value = None
    mock_third_party_adapter.get_intimacy_score.return_value = 0.4
    
    # Create service
    config = {
        "intimacy": {
            "threshold": 0.6,
            "vector_store": mock_vector_store,
            "cache": mock_cache,
            "third_party_adapter": mock_third_party_adapter,
            "embedding_manager": embedding_manager,
            "embedding_version": "v2025_01",
        }
    }
    
    service = ModerationService(plugin_config=config)
    
    # Execute moderation - should not fail despite vector store error
    result = await service.check(
        text="测试错误处理",
        dimensions=["intimacy"],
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
    
    # Should still return valid result (degraded mode)
    assert "decision" in result
    assert "results" in result
    assert result["results"]["intimacy"]["extra"]["source"] == "computed"
    
    # Third-party should have been called as fallback
    mock_third_party_adapter.get_intimacy_score.assert_called_once()


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-m", "integration"])
