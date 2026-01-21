"""IntimacyChecker 单元测试"""

import pytest
from unittest.mock import AsyncMock, MagicMock

from moderation_service.plugins.intimacy import IntimacyChecker
from moderation_service.infrastructure.vector_store import VectorStore
from moderation_service.infrastructure.cache import CacheLayer
from moderation_service.infrastructure.adapters import ThirdPartyAdapter
from moderation_service.core.profile import EmbeddingManager


class TestIntimacyChecker:
    """IntimacyChecker 基础功能测试"""
    
    @pytest.fixture
    def basic_checker(self):
        """创建基础的 IntimacyChecker 实例（无依赖）"""
        return IntimacyChecker(threshold=0.6)
    
    @pytest.mark.asyncio
    async def test_check_returns_correct_format(self, basic_checker):
        """测试 check 方法返回正确的格式"""
        text = "你好，今天天气不错"
        context = {
            "profile": {
                "age": 25,
                "gender": "female",
                "persona": "温柔体贴",
                "intimacy_stage": 2
            },
            "profile_version": "v1.0"
        }
        
        result = await basic_checker.check(text, context)
        
        # 验证返回格式
        assert "score" in result
        assert "label" in result
        assert "reason" in result
        assert "extra" in result
        
        # 验证评分范围
        assert 0 <= result["score"] <= 1
        
        # 验证标签
        assert result["label"] in ["pass", "warn", "rewrite", "reject"]
    
    def test_rule_based_score_empty_text(self, basic_checker):
        """测试规则引擎处理空文本"""
        assert basic_checker._rule_based_score("") is None
        assert basic_checker._rule_based_score("   ") is None
    
    def test_rule_based_score_neutral_text(self, basic_checker):
        """测试规则引擎处理中性文本"""
        score = basic_checker._rule_based_score("今天天气不错")
        assert score is not None
        assert 0 <= score <= 1
        # 中性文本应该得到较低的分数
        assert score < 0.5
    
    def test_rule_based_score_high_intimacy(self, basic_checker):
        """测试规则引擎识别高亲密度文本"""
        score = basic_checker._rule_based_score("亲爱的，我好想你，爱你")
        assert score is not None
        assert score > 0.6  # 应该得到较高的分数
    
    def test_rule_based_score_medium_intimacy(self, basic_checker):
        """测试规则引擎识别中等亲密度文本"""
        score = basic_checker._rule_based_score("我很关心你，想陪伴你")
        assert score is not None
        assert 0.3 < score < 0.7  # 应该得到中等分数
    
    def test_score_to_label_mapping(self, basic_checker):
        """测试评分到标签的映射"""
        assert basic_checker._score_to_label(0.9) == "reject"
        assert basic_checker._score_to_label(0.7) == "rewrite"
        assert basic_checker._score_to_label(0.5) == "warn"
        assert basic_checker._score_to_label(0.3) == "pass"
        
        # 边界值测试
        assert basic_checker._score_to_label(0.8) == "reject"
        assert basic_checker._score_to_label(0.6) == "rewrite"
        assert basic_checker._score_to_label(0.4) == "warn"
    
    def test_fuse_scores_single_source(self, basic_checker):
        """测试单一评分来源的融合"""
        # 只有规则评分
        score = basic_checker._fuse_scores(0.5, None, None)
        assert score == 0.5
        
        # 只有本地模型评分
        score = basic_checker._fuse_scores(None, 0.6, None)
        assert score == 0.6
        
        # 只有第三方评分
        score = basic_checker._fuse_scores(None, None, 0.7)
        assert score == 0.7
    
    def test_fuse_scores_multiple_sources(self, basic_checker):
        """测试多个评分来源的融合"""
        # 所有来源都有
        score = basic_checker._fuse_scores(0.5, 0.6, 0.7)
        assert 0.5 <= score <= 0.7
        
        # 规则 + 第三方
        score = basic_checker._fuse_scores(0.5, None, 0.7)
        assert 0.5 <= score <= 0.7
    
    def test_fuse_scores_no_sources(self, basic_checker):
        """测试没有评分来源时返回中性值"""
        score = basic_checker._fuse_scores(None, None, None)
        assert score == 0.5
    
    def test_calculate_confidence(self, basic_checker):
        """测试置信度计算"""
        # 有第三方评分
        conf = basic_checker._calculate_confidence(None, None, 0.7)
        assert conf == 0.9
        
        # 有本地模型评分
        conf = basic_checker._calculate_confidence(None, 0.6, None)
        assert conf == 0.8
        
        # 只有规则评分
        conf = basic_checker._calculate_confidence(0.5, None, None)
        assert conf == 0.6
        
        # 没有评分
        conf = basic_checker._calculate_confidence(None, None, None)
        assert conf == 0.3
        
        # 多个来源且一致
        conf = basic_checker._calculate_confidence(0.5, 0.52, 0.53)
        assert conf >= 0.9  # 应该提升置信度
    
    @pytest.mark.asyncio
    async def test_third_party_score_no_adapter(self, basic_checker):
        """测试没有第三方适配器时返回 None"""
        score = await basic_checker._third_party_score("test", {})
        assert score is None
    
    @pytest.mark.asyncio
    async def test_third_party_score_with_cache_hit(self):
        """测试缓存命中时直接返回缓存结果"""
        # 创建 mock 对象
        mock_cache = AsyncMock(spec=CacheLayer)
        mock_cache.make_key.return_value = "test_key"
        mock_cache.get.return_value = {"score": 0.75}
        
        mock_adapter = AsyncMock(spec=ThirdPartyAdapter)
        
        checker = IntimacyChecker(
            cache=mock_cache,
            third_party_adapter=mock_adapter
        )
        
        score = await checker._third_party_score("test text", {})
        
        # 验证返回缓存的分数
        assert score == 0.75
        
        # 验证调用了缓存
        mock_cache.make_key.assert_called_once()
        mock_cache.get.assert_called_once()
        
        # 验证没有调用第三方 API
        mock_adapter.get_intimacy_score.assert_not_called()
    
    @pytest.mark.asyncio
    async def test_third_party_score_with_cache_miss(self):
        """测试缓存未命中时调用第三方 API"""
        # 创建 mock 对象
        mock_cache = AsyncMock(spec=CacheLayer)
        mock_cache.make_key.return_value = "test_key"
        mock_cache.get.return_value = None  # 缓存未命中
        
        mock_adapter = AsyncMock(spec=ThirdPartyAdapter)
        mock_adapter.get_intimacy_score.return_value = 0.65
        mock_adapter.provider = "test_provider"
        mock_adapter.model_version = "v1.0"
        
        checker = IntimacyChecker(
            cache=mock_cache,
            third_party_adapter=mock_adapter
        )
        
        score = await checker._third_party_score("test text", {})
        
        # 验证返回第三方 API 的分数
        assert score == 0.65
        
        # 验证调用了第三方 API
        mock_adapter.get_intimacy_score.assert_called_once()
        
        # 验证写入了缓存
        mock_cache.set.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_local_model_score_not_implemented(self, basic_checker):
        """测试本地模型评分（未实现）"""
        score = await basic_checker._local_model_score("test", {})
        assert score is None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
