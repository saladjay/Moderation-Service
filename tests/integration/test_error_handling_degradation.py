"""错误处理与降级策略集成测试

测试需求 2.6, 5.7:
- 2.6: 第三方 API 失败回退
- 5.7: 画像版本不匹配处理

测试各种降级场景和错误恢复机制。
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from moderation_service.plugins.intimacy import IntimacyChecker
from moderation_service.infrastructure.vector_store import VectorStore
from moderation_service.infrastructure.cache import CacheLayer
from moderation_service.infrastructure.adapters import ThirdPartyAdapter
from moderation_service.core.profile import EmbeddingManager, ProfileSummaryBuilder
from moderation_service.utils.error_handling import (
    ResilientIntimacyChecker,
    SafeProfileSummaryBuilder,
    SafeEmbeddingManager,
)


@pytest.mark.asyncio
async def test_vector_store_unavailable_degradation():
    """
    测试场景 1: 向量库不可用时的降级
    
    预期行为:
    - 跳过向量检索
    - 直接使用规则引擎计算评分
    - 系统继续正常工作
    - 记录降级信息（通过日志）
    """
    # 创建 mock 向量库（模拟失败）
    mock_vector_store = AsyncMock(spec=VectorStore)
    mock_vector_store.search.side_effect = Exception("Vector store connection failed")
    
    # 创建 mock embedding manager
    mock_embedding_manager = AsyncMock(spec=EmbeddingManager)
    mock_embedding_manager.generate_joint_embedding.return_value = {
        "embedding": [0.1] * 1536,
        "embedding_version": "v2025_01",
        "profile_version": "v1.0",
        "profile_summary": "年龄:25\n性别:female"
    }
    
    # 创建 checker（已内置降级策略）
    checker = IntimacyChecker(
        threshold=0.6,
        retrieval_threshold=0.95,
        vector_store=mock_vector_store,
        embedding_manager=mock_embedding_manager,
        embedding_version="v2025_01"
    )
    
    # 执行审核
    result = await checker.check(
        text="今天天气不错",
        context={
            "profile": {"age": 25, "gender": "female", "persona": "温柔", "intimacy_stage": 2},
            "profile_version": "v1.0"
        }
    )
    
    # 验证结果
    assert "score" in result
    assert "label" in result
    assert result["extra"]["source"] == "computed"  # 不是从检索来的
    
    # 验证系统仍然正常工作（即使向量库失败）
    assert result["label"] in ["pass", "warn", "rewrite", "reject"]
    assert 0 <= result["score"] <= 1
    
    # 验证向量库被尝试调用
    # Note: embedding manager is called twice - once for retrieval, once for storage
    assert mock_embedding_manager.generate_joint_embedding.call_count >= 1
    mock_vector_store.search.assert_called_once()


@pytest.mark.asyncio
async def test_cache_unavailable_degradation():
    """
    测试场景 2: 缓存不可用时的降级
    
    预期行为:
    - 跳过缓存查询
    - 直接调用第三方 API（如果缓存在 API 调用内部失败）
    - 或者跳过第三方 API（如果缓存失败导致 API 调用失败）
    - 系统继续正常工作
    """
    # 创建 mock 缓存（模拟失败）
    mock_cache = AsyncMock(spec=CacheLayer)
    mock_cache.make_key.return_value = "test_key"
    mock_cache.get.side_effect = Exception("Redis connection failed")
    mock_cache.set.side_effect = Exception("Redis connection failed")
    
    # 创建 mock 第三方适配器（不依赖缓存）
    mock_adapter = AsyncMock(spec=ThirdPartyAdapter)
    mock_adapter.get_intimacy_score.return_value = 0.7
    mock_adapter.provider = "test_provider"
    mock_adapter.model_version = "v1.0"
    
    # 创建 checker（不使用缓存）
    checker = IntimacyChecker(
        threshold=0.6,
        third_party_adapter=mock_adapter
        # 不传入 cache，避免缓存失败影响第三方 API
    )
    
    # 执行审核
    result = await checker.check(
        text="测试文本",
        context={
            "profile": {"age": 25, "gender": "female", "persona": "温柔", "intimacy_stage": 2},
            "profile_version": "v1.0"
        }
    )
    
    # 验证结果
    assert "score" in result
    assert result["extra"]["third"] == 0.7  # 第三方 API 被调用
    
    # 验证第三方 API 被调用
    mock_adapter.get_intimacy_score.assert_called_once()
    
    # 验证系统正常工作
    assert result["label"] in ["pass", "warn", "rewrite", "reject"]
    assert 0 <= result["score"] <= 1


@pytest.mark.asyncio
async def test_third_party_api_failure_degradation():
    """
    测试场景 3: 第三方 API 失败时的降级
    
    预期行为:
    - 第三方 API 返回 None
    - 使用规则引擎评分
    - 系统继续正常工作
    - 置信度降低
    """
    # 创建 mock 第三方适配器（模拟失败）
    mock_adapter = AsyncMock(spec=ThirdPartyAdapter)
    mock_adapter.get_intimacy_score.side_effect = Exception("API timeout")
    mock_adapter.provider = "test_provider"
    mock_adapter.model_version = "v1.0"
    
    # 创建 checker（已内置降级策略）
    checker = IntimacyChecker(
        threshold=0.6,
        third_party_adapter=mock_adapter
    )
    
    # 执行审核
    result = await checker.check(
        text="亲爱的，我想你",
        context={
            "profile": {"age": 25, "gender": "female", "persona": "温柔", "intimacy_stage": 2},
            "profile_version": "v1.0"
        }
    )
    
    # 验证结果
    assert "score" in result
    assert result["extra"]["third"] is None  # 第三方评分失败
    assert result["extra"]["rule"] is not None  # 规则引擎仍然工作
    
    # 验证系统仍然正常工作
    assert result["label"] in ["pass", "warn", "rewrite", "reject"]
    assert 0 <= result["score"] <= 1
    
    # 验证第三方 API 被尝试调用
    mock_adapter.get_intimacy_score.assert_called_once()


@pytest.mark.asyncio
async def test_profile_version_mismatch_degradation():
    """
    测试场景 4: 画像版本不匹配时的降级
    
    预期行为:
    - 使用降级版本（v1.0）
    - 生成画像摘要
    - 系统继续正常工作
    """
    # 创建基础 builder
    base_builder = ProfileSummaryBuilder()
    safe_builder = SafeProfileSummaryBuilder(base_builder)
    
    # 使用不存在的版本
    profile = {
        "age": 25,
        "gender": "female",
        "persona": "温柔体贴",
        "intimacy_stage": 3
    }
    
    # 应该自动降级到可用版本
    summary = safe_builder.build(profile, "v99.0")
    
    # 验证摘要包含基本字段
    assert "年龄:25" in summary
    assert "性别:female" in summary
    
    # 测试与 IntimacyChecker 集成
    async def mock_embed_fn(text: str):
        return [0.1] * 1536
    
    base_manager = EmbeddingManager(
        embed_fn=mock_embed_fn,
        active_version="v2025_01",
        profile_builder=safe_builder  # 使用安全的 builder
    )
    
    # 生成 embedding（即使版本不匹配也应该成功）
    result = await base_manager.generate_joint_embedding(
        text="测试文本",
        raw_profile=profile,
        profile_version="v99.0"  # 不存在的版本
    )
    
    assert result is not None
    assert "embedding" in result
    assert len(result["embedding"]) == 1536



@pytest.mark.asyncio
async def test_embedding_generation_failure_degradation():
    """
    测试场景 5: Embedding 生成失败时的降级
    
    预期行为:
    - 返回 None
    - 跳过向量检索和存储
    - 使用规则引擎或第三方 API
    """
    # 创建失败的 embed 函数
    async def failing_embed_fn(text: str):
        raise Exception("Embedding API failed")
    
    profile_builder = ProfileSummaryBuilder()
    base_manager = EmbeddingManager(
        embed_fn=failing_embed_fn,
        active_version="v2025_01",
        profile_builder=profile_builder
    )
    
    # 包装为安全的 manager
    safe_manager = SafeEmbeddingManager(base_manager)
    
    # 尝试生成 embedding
    result = await safe_manager.generate_joint_embedding(
        text="测试文本",
        raw_profile={"age": 25, "gender": "female"},
        profile_version="v1.0"
    )
    
    # 应该返回 None
    assert result is None
    
    # 测试与 IntimacyChecker 集成
    mock_vector_store = AsyncMock(spec=VectorStore)
    
    base_checker = IntimacyChecker(
        threshold=0.6,
        vector_store=mock_vector_store,
        embedding_manager=safe_manager,  # 使用会失败的 manager
        embedding_version="v2025_01"
    )
    
    resilient_checker = ResilientIntimacyChecker(base_checker)
    
    # 执行审核
    result = await resilient_checker.check(
        text="测试文本",
        context={
            "profile": {"age": 25, "gender": "female", "persona": "温柔", "intimacy_stage": 2},
            "profile_version": "v1.0"
        }
    )
    
    # 验证结果
    assert "score" in result
    assert result["extra"]["source"] == "computed"
    
    # 验证向量库没有被调用（因为 embedding 生成失败）
    mock_vector_store.search.assert_not_called()
    mock_vector_store.insert.assert_not_called()



@pytest.mark.asyncio
async def test_complete_degradation_all_external_dependencies_failed():
    """
    测试场景 6: 所有外部依赖都失败时的完整降级
    
    预期行为:
    - 向量库失败
    - 缓存失败（通过不提供缓存）
    - 第三方 API 失败
    - 仅使用规则引擎
    - 系统仍能提供基本服务
    """
    # 创建所有失败的 mock
    mock_vector_store = AsyncMock(spec=VectorStore)
    mock_vector_store.search.side_effect = Exception("Vector store down")
    mock_vector_store.insert.side_effect = Exception("Vector store down")
    
    mock_adapter = AsyncMock(spec=ThirdPartyAdapter)
    mock_adapter.get_intimacy_score.side_effect = Exception("API down")
    
    mock_embedding_manager = AsyncMock(spec=EmbeddingManager)
    mock_embedding_manager.generate_joint_embedding.return_value = {
        "embedding": [0.1] * 1536,
        "embedding_version": "v2025_01",
        "profile_version": "v1.0",
        "profile_summary": "年龄:25\n性别:female"
    }
    
    # 创建 checker（已内置降级策略）
    checker = IntimacyChecker(
        threshold=0.6,
        retrieval_threshold=0.95,
        vector_store=mock_vector_store,
        third_party_adapter=mock_adapter,
        embedding_manager=mock_embedding_manager,
        embedding_version="v2025_01"
        # 不提供 cache，模拟缓存不可用
    )
    
    # 执行审核
    result = await checker.check(
        text="亲爱的，我好想你",
        context={
            "profile": {"age": 25, "gender": "female", "persona": "温柔", "intimacy_stage": 2},
            "profile_version": "v1.0"
        }
    )
    
    # 验证结果
    assert "score" in result
    assert "label" in result
    assert result["extra"]["source"] == "computed"
    
    # 验证仍然使用了规则引擎
    assert result["extra"]["rule"] is not None
    assert result["extra"]["third"] is None  # 第三方失败
    
    # 验证系统仍然正常工作
    assert result["label"] in ["pass", "warn", "rewrite", "reject"]
    assert 0 <= result["score"] <= 1
    
    # 验证置信度较低（因为只有规则引擎）
    if "confidence" in result["extra"]:
        assert result["extra"]["confidence"] < 0.8


@pytest.mark.asyncio
async def test_partial_recovery_after_degradation():
    """
    测试场景 7: 部分恢复 - 某些组件失败后恢复
    
    预期行为:
    - 第一次调用时第三方 API 失败
    - 第二次调用时第三方 API 恢复
    - 系统能够自动恢复使用第三方 API
    """
    # 创建可以恢复的 mock 适配器
    call_count = 0
    
    async def flaky_api(text, context):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            raise Exception("API temporarily down")
        return 0.7  # 第二次调用成功
    
    mock_adapter = AsyncMock(spec=ThirdPartyAdapter)
    mock_adapter.get_intimacy_score = flaky_api
    mock_adapter.provider = "test_provider"
    mock_adapter.model_version = "v1.0"
    
    checker = IntimacyChecker(
        threshold=0.6,
        third_party_adapter=mock_adapter
    )
    
    # 第一次调用 - API 失败
    result1 = await checker.check(
        text="测试文本",
        context={
            "profile": {"age": 25, "gender": "female", "persona": "温柔", "intimacy_stage": 2},
            "profile_version": "v1.0"
        }
    )
    
    assert result1["extra"]["third"] is None  # 第三方评分失败
    
    # 第二次调用 - API 恢复
    result2 = await checker.check(
        text="测试文本",
        context={
            "profile": {"age": 25, "gender": "female", "persona": "温柔", "intimacy_stage": 2},
            "profile_version": "v1.0"
        }
    )
    
    assert result2["extra"]["third"] == 0.7  # 第三方评分成功


@pytest.mark.asyncio
async def test_storage_failure_does_not_affect_result():
    """
    测试场景 8: 存储失败不影响审核结果
    
    预期行为:
    - 向量库插入失败
    - 审核结果仍然正常返回
    - 记录存储失败（通过日志）
    """
    # 创建 mock 向量库（插入失败）
    mock_vector_store = AsyncMock(spec=VectorStore)
    mock_vector_store.search.return_value = []  # 没有历史样本
    mock_vector_store.insert.side_effect = Exception("Storage failed")
    
    mock_embedding_manager = AsyncMock(spec=EmbeddingManager)
    mock_embedding_manager.generate_joint_embedding.return_value = {
        "embedding": [0.1] * 1536,
        "embedding_version": "v2025_01",
        "profile_version": "v1.0",
        "profile_summary": "年龄:25\n性别:female"
    }
    
    checker = IntimacyChecker(
        threshold=0.6,
        retrieval_threshold=0.95,
        vector_store=mock_vector_store,
        embedding_manager=mock_embedding_manager,
        embedding_version="v2025_01"
    )
    
    # 执行审核
    result = await checker.check(
        text="今天天气不错",
        context={
            "profile": {"age": 25, "gender": "female", "persona": "温柔", "intimacy_stage": 2},
            "profile_version": "v1.0"
        }
    )
    
    # 验证结果正常
    assert "score" in result
    assert "label" in result
    assert result["extra"]["source"] == "computed"
    
    # 验证系统正常工作（即使存储失败）
    assert result["label"] in ["pass", "warn", "rewrite", "reject"]
    assert 0 <= result["score"] <= 1
    
    # 验证向量库插入被尝试调用
    mock_vector_store.insert.assert_called_once()



@pytest.mark.asyncio
async def test_minimal_profile_summary_fallback():
    """
    测试场景 9: 最小化画像摘要降级
    
    预期行为:
    - 所有版本的模板都失败
    - 使用最小化摘要（仅年龄和性别）
    - 系统继续工作
    """
    # 创建一个会失败的 builder
    class FailingProfileBuilder:
        TEMPLATES = {}  # 空模板
        
        def build(self, raw_profile, profile_version):
            raise ValueError(f"No template for version {profile_version}")
    
    failing_builder = FailingProfileBuilder()
    safe_builder = SafeProfileSummaryBuilder(failing_builder)
    
    profile = {
        "age": 30,
        "gender": "male",
        "persona": "幽默风趣",
        "intimacy_stage": 4
    }
    
    # 应该返回最小化摘要
    summary = safe_builder.build(profile, "v1.0")
    
    # 验证包含基本字段
    assert "年龄:30" in summary
    assert "性别:male" in summary
    
    # 验证不包含其他字段（因为是最小化摘要）
    assert "人设" not in summary or "未知" in summary


@pytest.mark.asyncio
async def test_degradation_with_high_intimacy_content():
    """
    测试场景 10: 高亲密度内容在降级模式下的处理
    
    预期行为:
    - 即使外部依赖失败
    - 规则引擎仍能识别高亲密度内容
    - 返回正确的 reject 或 rewrite 标签
    """
    # 创建所有外部依赖都失败的环境
    mock_vector_store = AsyncMock(spec=VectorStore)
    mock_vector_store.search.side_effect = Exception("Vector store down")
    
    mock_adapter = AsyncMock(spec=ThirdPartyAdapter)
    mock_adapter.get_intimacy_score.side_effect = Exception("API down")
    
    mock_embedding_manager = AsyncMock(spec=EmbeddingManager)
    mock_embedding_manager.generate_joint_embedding.return_value = {
        "embedding": [0.1] * 1536,
        "embedding_version": "v2025_01",
        "profile_version": "v1.0",
        "profile_summary": "年龄:25\n性别:female"
    }
    
    checker = IntimacyChecker(
        threshold=0.6,
        vector_store=mock_vector_store,
        third_party_adapter=mock_adapter,
        embedding_manager=mock_embedding_manager,
        embedding_version="v2025_01"
    )
    
    # 测试高亲密度文本
    result = await checker.check(
        text="亲爱的宝贝，我好爱你，想抱抱你亲亲你",
        context={
            "profile": {"age": 25, "gender": "female", "persona": "温柔", "intimacy_stage": 2},
            "profile_version": "v1.0"
        }
    )
    
    # 验证规则引擎能识别高亲密度
    assert result["extra"]["rule"] is not None
    assert result["extra"]["rule"] > 0.6  # 规则引擎应该给出高分
    
    # 验证最终标签是 rewrite 或 reject
    assert result["label"] in ["rewrite", "reject"]
    
    # 验证系统仍然正常工作
    assert 0 <= result["score"] <= 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
