"""错误处理与降级策略测试

测试需求 2.6, 5.7:
- 2.6: 第三方 API 失败回退
- 5.7: 画像版本不匹配处理
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from moderation_service.utils.error_handling import (
    ErrorHandler,
    DegradationMode,
    SafeProfileSummaryBuilder,
    SafeEmbeddingManager,
    ResilientIntimacyChecker,
    with_vector_store_fallback,
    with_cache_fallback,
    with_third_party_fallback,
)
from moderation_service.core.profile import ProfileSummaryBuilder, EmbeddingManager


class TestErrorHandler:
    """测试 ErrorHandler 类"""
    
    @pytest.mark.asyncio
    async def test_handle_vector_store_error(self):
        """测试向量库错误处理"""
        error = Exception("Vector store connection failed")
        result = await ErrorHandler.handle_vector_store_error(
            error=error,
            operation="search",
            fallback_value=[]
        )
        
        assert result == []
    
    @pytest.mark.asyncio
    async def test_handle_cache_error(self):
        """测试缓存错误处理"""
        error = Exception("Redis connection failed")
        result = await ErrorHandler.handle_cache_error(
            error=error,
            operation="get",
            fallback_value=None
        )
        
        assert result is None
    
    @pytest.mark.asyncio
    async def test_handle_third_party_api_error_with_fallback(self):
        """测试第三方 API 错误处理（带降级评分）"""
        error = Exception("API timeout")
        result = await ErrorHandler.handle_third_party_api_error(
            error=error,
            provider="openai",
            fallback_score=0.5
        )
        
        assert result == 0.5
    
    @pytest.mark.asyncio
    async def test_handle_third_party_api_error_without_fallback(self):
        """测试第三方 API 错误处理（无降级评分）"""
        error = Exception("API timeout")
        result = await ErrorHandler.handle_third_party_api_error(
            error=error,
            provider="openai",
            fallback_score=None
        )
        
        assert result is None
    
    def test_handle_profile_version_mismatch_with_fallback(self):
        """测试画像版本不匹配处理（降级版本可用）"""
        result = ErrorHandler.handle_profile_version_mismatch(
            profile_version="v3.0",
            available_versions=["v1.0", "v2.0"],
            fallback_version="v1.0"
        )
        
        assert result == "v1.0"
    
    def test_handle_profile_version_mismatch_fallback_unavailable(self):
        """测试画像版本不匹配处理（降级版本不可用）"""
        result = ErrorHandler.handle_profile_version_mismatch(
            profile_version="v3.0",
            available_versions=["v1.0", "v2.0"],
            fallback_version="v0.5"
        )
        
        # 应该使用第一个可用版本
        assert result == "v1.0"
    
    @pytest.mark.asyncio
    async def test_handle_embedding_generation_error(self):
        """测试 Embedding 生成错误处理"""
        error = Exception("Embedding API failed")
        
        # 不应抛出异常
        await ErrorHandler.handle_embedding_generation_error(
            error=error,
            text="test text",
            profile={"age": 25}
        )


class TestDecorators:
    """测试错误处理装饰器"""
    
    @pytest.mark.asyncio
    async def test_with_vector_store_fallback_success(self):
        """测试向量库装饰器（成功情况）"""
        @with_vector_store_fallback(fallback_value=[])
        async def search_vectors():
            return [{"id": "1", "score": 0.9}]
        
        result = await search_vectors()
        assert len(result) == 1
        assert result[0]["id"] == "1"
    
    @pytest.mark.asyncio
    async def test_with_vector_store_fallback_failure(self):
        """测试向量库装饰器（失败情况）"""
        @with_vector_store_fallback(fallback_value=[])
        async def search_vectors():
            raise Exception("Connection failed")
        
        result = await search_vectors()
        assert result == []
    
    @pytest.mark.asyncio
    async def test_with_cache_fallback_success(self):
        """测试缓存装饰器（成功情况）"""
        @with_cache_fallback(fallback_value=None)
        async def get_from_cache():
            return {"score": 0.8}
        
        result = await get_from_cache()
        assert result["score"] == 0.8
    
    @pytest.mark.asyncio
    async def test_with_cache_fallback_failure(self):
        """测试缓存装饰器（失败情况）"""
        @with_cache_fallback(fallback_value=None)
        async def get_from_cache():
            raise Exception("Redis down")
        
        result = await get_from_cache()
        assert result is None
    
    @pytest.mark.asyncio
    async def test_with_third_party_fallback_success(self):
        """测试第三方 API 装饰器（成功情况）"""
        @with_third_party_fallback(provider="openai", fallback_score=None)
        async def call_api():
            return 0.75
        
        result = await call_api()
        assert result == 0.75
    
    @pytest.mark.asyncio
    async def test_with_third_party_fallback_failure(self):
        """测试第三方 API 装饰器（失败情况）"""
        @with_third_party_fallback(provider="openai", fallback_score=0.5)
        async def call_api():
            raise Exception("API timeout")
        
        result = await call_api()
        assert result == 0.5


class TestSafeProfileSummaryBuilder:
    """测试安全的画像摘要生成器"""
    
    def test_build_with_valid_version(self):
        """测试使用有效版本生成摘要"""
        base_builder = ProfileSummaryBuilder()
        safe_builder = SafeProfileSummaryBuilder(base_builder)
        
        profile = {
            "age": 25,
            "gender": "女",
            "persona": "温柔体贴",
            "intimacy_stage": 3
        }
        
        result = safe_builder.build(profile, "v1.0")
        
        assert "年龄:25" in result
        assert "性别:女" in result
        assert "人设:温柔体贴" in result
        assert "亲密阶段:3" in result
    
    def test_build_with_invalid_version_fallback(self):
        """测试使用无效版本时的降级策略"""
        base_builder = ProfileSummaryBuilder()
        safe_builder = SafeProfileSummaryBuilder(base_builder)
        
        profile = {
            "age": 25,
            "gender": "女",
            "persona": "温柔体贴",
            "intimacy_stage": 3
        }
        
        # 使用不存在的版本，应该降级到最新版本
        result = safe_builder.build(profile, "v99.0")
        
        # 应该包含基本字段
        assert "年龄:25" in result
        assert "性别:女" in result
    
    def test_build_minimal_summary(self):
        """测试最小化摘要生成"""
        base_builder = ProfileSummaryBuilder()
        safe_builder = SafeProfileSummaryBuilder(base_builder)
        
        profile = {
            "age": 30,
            "gender": "男"
        }
        
        result = safe_builder._build_minimal_summary(profile)
        
        assert "年龄:30" in result
        assert "性别:男" in result


class TestSafeEmbeddingManager:
    """测试安全的 Embedding 管理器"""
    
    @pytest.mark.asyncio
    async def test_generate_joint_embedding_success(self):
        """测试成功生成联合 embedding"""
        # Mock embed function
        async def mock_embed_fn(text: str):
            return [0.1] * 1536
        
        profile_builder = ProfileSummaryBuilder()
        base_manager = EmbeddingManager(
            embed_fn=mock_embed_fn,
            active_version="v2025_01",
            profile_builder=profile_builder
        )
        safe_manager = SafeEmbeddingManager(base_manager)
        
        profile = {
            "age": 25,
            "gender": "女",
            "persona": "温柔",
            "intimacy_stage": 3
        }
        
        result = await safe_manager.generate_joint_embedding(
            text="你好",
            raw_profile=profile,
            profile_version="v1.0"
        )
        
        assert result is not None
        assert "embedding" in result
        assert len(result["embedding"]) == 1536
    
    @pytest.mark.asyncio
    async def test_generate_joint_embedding_failure(self):
        """测试 embedding 生成失败时的处理"""
        # Mock embed function that fails
        async def mock_embed_fn(text: str):
            raise Exception("API failed")
        
        profile_builder = ProfileSummaryBuilder()
        base_manager = EmbeddingManager(
            embed_fn=mock_embed_fn,
            active_version="v2025_01",
            profile_builder=profile_builder
        )
        safe_manager = SafeEmbeddingManager(base_manager)
        
        profile = {
            "age": 25,
            "gender": "女",
            "persona": "温柔",
            "intimacy_stage": 3
        }
        
        result = await safe_manager.generate_joint_embedding(
            text="你好",
            raw_profile=profile,
            profile_version="v1.0"
        )
        
        # 应该返回 None
        assert result is None


class TestResilientIntimacyChecker:
    """测试弹性的亲密度审核插件"""
    
    @pytest.mark.asyncio
    async def test_check_with_all_components_working(self):
        """测试所有组件正常工作时的审核"""
        # Mock base checker
        base_checker = MagicMock()
        base_checker.vector_store = MagicMock()
        base_checker.embedding_manager = MagicMock()
        base_checker.retrieval_threshold = 0.95
        base_checker._retrieve_similar = AsyncMock(return_value=None)
        base_checker._rule_based_score = MagicMock(return_value=0.6)
        base_checker._local_model_score = AsyncMock(return_value=None)
        base_checker._third_party_score = AsyncMock(return_value=0.7)
        base_checker._fuse_scores = MagicMock(return_value=0.65)
        base_checker._score_to_label = MagicMock(return_value="rewrite")
        base_checker._calculate_confidence = MagicMock(return_value=0.8)
        base_checker._store_sample = AsyncMock()
        
        resilient_checker = ResilientIntimacyChecker(base_checker)
        
        result = await resilient_checker.check(
            text="你好",
            context={"profile": {"age": 25}, "profile_version": "v1.0"}
        )
        
        assert result["score"] == 0.65
        assert result["label"] == "rewrite"
        assert "degradation" in result["extra"]
        assert len(result["extra"]["degradation"]) == 0  # 没有降级
    
    @pytest.mark.asyncio
    async def test_check_with_vector_store_failure(self):
        """测试向量库失败时的降级"""
        base_checker = MagicMock()
        base_checker.vector_store = MagicMock()
        base_checker.embedding_manager = MagicMock()
        base_checker.retrieval_threshold = 0.95
        base_checker._retrieve_similar = AsyncMock(side_effect=Exception("Vector store down"))
        base_checker._rule_based_score = MagicMock(return_value=0.6)
        base_checker._local_model_score = AsyncMock(return_value=None)
        base_checker._third_party_score = AsyncMock(return_value=None)
        base_checker._fuse_scores = MagicMock(return_value=0.6)
        base_checker._score_to_label = MagicMock(return_value="rewrite")
        base_checker._calculate_confidence = MagicMock(return_value=0.6)
        base_checker._store_sample = AsyncMock()
        
        resilient_checker = ResilientIntimacyChecker(base_checker)
        
        result = await resilient_checker.check(
            text="你好",
            context={"profile": {"age": 25}, "profile_version": "v1.0"}
        )
        
        assert result["score"] == 0.6
        assert "degradation" in result["extra"]
        assert len(result["extra"]["degradation"]) == 1
        assert result["extra"]["degradation"][0]["component"] == "vector_store"
    
    @pytest.mark.asyncio
    async def test_check_with_all_scoring_failed(self):
        """测试所有评分来源都失败时的降级"""
        base_checker = MagicMock()
        base_checker.vector_store = None
        base_checker.embedding_manager = None
        base_checker._rule_based_score = MagicMock(side_effect=Exception("Rule failed"))
        base_checker._local_model_score = AsyncMock(side_effect=Exception("Model failed"))
        base_checker._third_party_score = AsyncMock(side_effect=Exception("API failed"))
        base_checker._fuse_scores = MagicMock(side_effect=Exception("Fusion failed"))
        base_checker._score_to_label = MagicMock(return_value="warn")
        
        resilient_checker = ResilientIntimacyChecker(base_checker)
        
        result = await resilient_checker.check(
            text="你好",
            context={"profile": {"age": 25}, "profile_version": "v1.0"}
        )
        
        # 应该使用中性评分 0.5
        assert result["score"] == 0.5
        assert "degradation" in result["extra"]
        assert len(result["extra"]["degradation"]) == 4  # 所有组件都降级
    
    @pytest.mark.asyncio
    async def test_check_with_storage_failure(self):
        """测试存储失败时的降级"""
        base_checker = MagicMock()
        base_checker.vector_store = MagicMock()
        base_checker.embedding_manager = MagicMock()
        base_checker.retrieval_threshold = 0.95
        base_checker._retrieve_similar = AsyncMock(return_value=None)
        base_checker._rule_based_score = MagicMock(return_value=0.6)
        base_checker._local_model_score = AsyncMock(return_value=None)
        base_checker._third_party_score = AsyncMock(return_value=None)
        base_checker._fuse_scores = MagicMock(return_value=0.6)
        base_checker._score_to_label = MagicMock(return_value="rewrite")
        base_checker._calculate_confidence = MagicMock(return_value=0.6)
        base_checker._store_sample = AsyncMock(side_effect=Exception("Storage failed"))
        
        resilient_checker = ResilientIntimacyChecker(base_checker)
        
        result = await resilient_checker.check(
            text="你好",
            context={"profile": {"age": 25}, "profile_version": "v1.0"}
        )
        
        # 审核应该成功，但有存储降级
        assert result["score"] == 0.6
        assert "degradation" in result["extra"]
        degradation_components = [d["component"] for d in result["extra"]["degradation"]]
        assert "vector_store" in degradation_components
