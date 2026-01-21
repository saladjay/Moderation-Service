"""IntimacyChecker 集成测试 - 演示完整工作流程"""

import pytest
from unittest.mock import AsyncMock

from moderation_service.plugins.intimacy import IntimacyChecker
from moderation_service.infrastructure.vector_store import VectorStore
from moderation_service.infrastructure.cache import CacheLayer
from moderation_service.infrastructure.adapters import ThirdPartyAdapter
from moderation_service.core.profile import EmbeddingManager, ProfileSummaryBuilder


class MockEmbedFunction:
    """模拟 embedding 生成函数"""
    
    async def __call__(self, text: str) -> list[float]:
        """返回固定长度的模拟向量"""
        # 简单的模拟：基于文本长度生成向量
        return [0.1] * 1536


@pytest.mark.asyncio
async def test_intimacy_checker_full_workflow():
    """测试 IntimacyChecker 的完整工作流程（不依赖外部服务）"""
    
    # 创建基础的 checker（只使用规则引擎）
    checker = IntimacyChecker(threshold=0.6)
    
    # 测试用例 1: 低亲密度文本
    result1 = await checker.check(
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
    
    assert result1["label"] == "pass"
    assert result1["score"] < 0.4
    assert result1["extra"]["source"] == "computed"
    
    # 测试用例 2: 高亲密度文本
    result2 = await checker.check(
        text="亲爱的，我好想你，爱你",
        context={
            "profile": {
                "age": 25,
                "gender": "female",
                "persona": "温柔体贴",
                "intimacy_stage": 5
            },
            "profile_version": "v1.0"
        }
    )
    
    assert result2["label"] in ["rewrite", "reject"]
    assert result2["score"] > 0.6
    assert result2["extra"]["source"] == "computed"
    
    # 测试用例 3: 中等亲密度文本
    result3 = await checker.check(
        text="我很关心你，希望能陪伴你",
        context={
            "profile": {
                "age": 25,
                "gender": "female",
                "persona": "温柔体贴",
                "intimacy_stage": 3
            },
            "profile_version": "v1.0"
        }
    )
    
    # 中等亲密度关键词会得到中等分数
    assert result3["label"] in ["pass", "warn", "rewrite"]
    assert 0.2 < result3["score"] < 0.7
    assert result3["extra"]["source"] == "computed"


@pytest.mark.asyncio
async def test_intimacy_checker_with_vector_retrieval():
    """测试带向量检索的完整流程"""
    
    # 创建 mock 对象
    mock_vector_store = AsyncMock(spec=VectorStore)
    mock_embedding_manager = AsyncMock(spec=EmbeddingManager)
    
    # 模拟 embedding 生成
    mock_embedding_manager.generate_joint_embedding.return_value = {
        "embedding": [0.1] * 1536,
        "embedding_version": "v2025_01",
        "profile_version": "v1.0",
        "profile_summary": "年龄:25\n性别:female\n人设:温柔体贴\n亲密阶段:3"
    }
    
    # 模拟向量检索返回高相似度样本
    mock_vector_store.search.return_value = [
        {
            "id": "test-id-123",
            "similarity": 0.96,  # 高于阈值 0.95
            "text": "今天天气不错",
            "profile_version": "v1.0",
            "raw_profile": {},
            "profile_summary": "年龄:25\n性别:female",
            "result": {
                "score": 0.3,
                "label": "pass",
                "confidence": 0.9,
                "source": "computed"
            },
            "embedding_version": "v2025_01",
            "metadata": {}
        }
    ]
    
    checker = IntimacyChecker(
        threshold=0.6,
        retrieval_threshold=0.95,
        vector_store=mock_vector_store,
        embedding_manager=mock_embedding_manager,
        embedding_version="v2025_01"
    )
    
    # 执行检查
    result = await checker.check(
        text="今天天气真好",
        context={
            "profile": {
                "age": 25,
                "gender": "female",
                "persona": "温柔体贴",
                "intimacy_stage": 3
            },
            "profile_version": "v1.0"
        }
    )
    
    # 验证结果来自检索
    assert result["extra"]["source"] == "retrieval"
    assert result["score"] == 0.3
    assert result["label"] == "pass"
    assert "similarity" in result["extra"]
    assert result["extra"]["similarity"] == 0.96
    
    # 验证调用了向量检索
    mock_embedding_manager.generate_joint_embedding.assert_called_once()
    mock_vector_store.search.assert_called_once()
    
    # 验证没有存储新样本（因为复用了历史结果）
    mock_vector_store.insert.assert_not_called()


@pytest.mark.asyncio
async def test_intimacy_checker_with_cache_and_third_party():
    """测试带缓存和第三方 API 的完整流程"""
    
    # 创建 mock 对象
    mock_cache = AsyncMock(spec=CacheLayer)
    mock_adapter = AsyncMock(spec=ThirdPartyAdapter)
    
    # 模拟缓存未命中
    mock_cache.make_key.return_value = "test_cache_key"
    mock_cache.get.return_value = None
    
    # 模拟第三方 API 返回
    mock_adapter.get_intimacy_score.return_value = 0.75
    mock_adapter.provider = "test_provider"
    mock_adapter.model_version = "v1.0"
    
    checker = IntimacyChecker(
        threshold=0.6,
        cache=mock_cache,
        third_party_adapter=mock_adapter
    )
    
    # 执行检查
    result = await checker.check(
        text="测试文本",
        context={
            "profile": {
                "age": 25,
                "gender": "female",
                "persona": "温柔体贴",
                "intimacy_stage": 3
            },
            "profile_version": "v1.0"
        }
    )
    
    # 验证结果
    # 第三方评分 0.75 权重 0.7，规则评分权重 0.4，融合后会在 0.5-0.75 之间
    assert result["label"] in ["warn", "rewrite"]  # 可能是 warn 或 rewrite
    assert result["extra"]["third"] == 0.75
    assert result["extra"]["source"] == "computed"
    
    # 验证调用了缓存
    mock_cache.get.assert_called_once()
    
    # 验证调用了第三方 API
    mock_adapter.get_intimacy_score.assert_called_once()
    
    # 验证写入了缓存
    mock_cache.set.assert_called_once()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
