"""亲密度审核插件属性测试

Feature: moderation-service
- Property 2: 亲密度评分范围约束
- Property 3: 评分到标签的确定性映射
- Property 4: 向量检索优先性

验证需求：2.2, 2.3, 3.4, 3.6
"""

import pytest
from hypothesis import given, strategies as st, settings, assume
from unittest.mock import AsyncMock, MagicMock

from moderation_service.plugins.intimacy import IntimacyChecker
from moderation_service.infrastructure.vector_store import VectorStore
from moderation_service.infrastructure.cache import CacheLayer
from moderation_service.infrastructure.adapters import ThirdPartyAdapter
from moderation_service.core.profile import EmbeddingManager, ProfileSummaryBuilder


class TestIntimacyCheckerProperties:
    """亲密度审核插件属性测试类"""
    
    @pytest.mark.property
    @given(
        text=st.text(min_size=1, max_size=1000),
        age=st.one_of(st.none(), st.integers(min_value=0, max_value=120)),
        gender=st.one_of(st.none(), st.text(min_size=1, max_size=10)),
        persona=st.one_of(st.none(), st.text(min_size=1, max_size=100)),
        intimacy_stage=st.one_of(st.none(), st.integers(min_value=0, max_value=10)),
    )
    @settings(max_examples=100)
    @pytest.mark.asyncio
    async def test_property_2_intimacy_score_range_constraint(
        self,
        text,
        age,
        gender,
        persona,
        intimacy_stage,
    ):
        """
        属性 2：亲密度评分范围约束
        
        对于任何文本和用户画像输入，Intimacy_Checker 返回的 score 字段
        必须在 0 到 1 之间（包含边界值）。
        
        验证需求：2.2
        """
        # 创建基础的 IntimacyChecker（不依赖外部服务）
        checker = IntimacyChecker(threshold=0.6)
        
        # 构造上下文
        context = {
            "profile": {
                "age": age,
                "gender": gender,
                "persona": persona,
                "intimacy_stage": intimacy_stage,
            },
            "profile_version": "v1.0"
        }
        
        # 执行审核
        result = await checker.check(text, context)
        
        # 验证评分在 0 到 1 之间
        score = result["score"]
        assert 0.0 <= score <= 1.0, (
            f"评分超出范围 [0, 1]: score={score}, "
            f"text='{text[:50]}...', profile={context['profile']}"
        )
        
        # 验证评分是浮点数
        assert isinstance(score, (int, float)), (
            f"评分类型错误: type={type(score)}, score={score}"
        )
    
    @pytest.mark.property
    @given(
        text=st.text(min_size=1, max_size=1000),
        rule_score=st.one_of(
            st.none(),
            st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False)
        ),
        local_score=st.one_of(
            st.none(),
            st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False)
        ),
        third_score=st.one_of(
            st.none(),
            st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False)
        ),
    )
    @settings(max_examples=100)
    @pytest.mark.asyncio
    async def test_property_2_score_range_with_mocked_sources(
        self,
        text,
        rule_score,
        local_score,
        third_score,
    ):
        """
        属性 2：亲密度评分范围约束（模拟多个评分来源）
        
        对于任何文本和任意组合的评分来源（规则、本地模型、第三方），
        融合后的最终评分必须在 0 到 1 之间。
        
        验证需求：2.2
        """
        # 创建 mock 的第三方适配器
        mock_adapter = None
        if third_score is not None:
            mock_adapter = AsyncMock(spec=ThirdPartyAdapter)
            mock_adapter.get_intimacy_score.return_value = third_score
            mock_adapter.provider = "test_provider"
            mock_adapter.model_version = "v1.0"
        
        # 创建 checker
        checker = IntimacyChecker(
            threshold=0.6,
            third_party_adapter=mock_adapter
        )
        
        # Mock 规则引擎和本地模型
        original_rule = checker._rule_based_score
        original_local = checker._local_model_score
        
        def mock_rule(t):
            return rule_score if rule_score is not None else original_rule(t)
        
        async def mock_local(t, c):
            return local_score if local_score is not None else await original_local(t, c)
        
        checker._rule_based_score = mock_rule
        checker._local_model_score = mock_local
        
        # 执行审核
        context = {
            "profile": {
                "age": 25,
                "gender": "female",
                "persona": "温柔",
                "intimacy_stage": 2
            },
            "profile_version": "v1.0"
        }
        
        result = await checker.check(text, context)
        
        # 验证最终评分在 0 到 1 之间
        score = result["score"]
        assert 0.0 <= score <= 1.0, (
            f"融合后的评分超出范围 [0, 1]: score={score}, "
            f"rule={rule_score}, local={local_score}, third={third_score}"
        )
    
    @pytest.mark.property
    @given(
        score=st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False),
    )
    @settings(max_examples=100)
    def test_property_3_score_to_label_deterministic_mapping(self, score):
        """
        属性 3：评分到标签的确定性映射
        
        对于任何给定的评分和阈值配置，相同的评分必须始终映射到相同的标签
        （pass、warn、rewrite 或 reject）。
        
        验证需求：2.3
        """
        checker = IntimacyChecker(threshold=0.6)
        
        # 多次调用应该返回相同的标签
        label1 = checker._score_to_label(score)
        label2 = checker._score_to_label(score)
        label3 = checker._score_to_label(score)
        
        assert label1 == label2 == label3, (
            f"相同评分产生了不同的标签: score={score}, "
            f"label1={label1}, label2={label2}, label3={label3}"
        )
        
        # 验证标签是有效值
        valid_labels = ["pass", "warn", "rewrite", "reject"]
        assert label1 in valid_labels, (
            f"标签不在有效值范围内: label={label1}, valid={valid_labels}"
        )
    
    @pytest.mark.property
    @given(
        score=st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False),
    )
    @settings(max_examples=100)
    def test_property_3_score_to_label_boundary_consistency(self, score):
        """
        属性 3：评分到标签的边界一致性
        
        对于任何评分，标签映射必须遵循明确的边界规则：
        - score >= 0.8: reject
        - 0.6 <= score < 0.8: rewrite
        - 0.4 <= score < 0.6: warn
        - score < 0.4: pass
        
        验证需求：2.3
        """
        checker = IntimacyChecker(threshold=0.6)
        
        label = checker._score_to_label(score)
        
        # 验证标签符合边界规则
        if score >= 0.8:
            assert label == "reject", (
                f"评分 {score} >= 0.8 应该映射到 'reject'，但得到 '{label}'"
            )
        elif score >= 0.6:
            assert label == "rewrite", (
                f"评分 {score} >= 0.6 且 < 0.8 应该映射到 'rewrite'，但得到 '{label}'"
            )
        elif score >= 0.4:
            assert label == "warn", (
                f"评分 {score} >= 0.4 且 < 0.6 应该映射到 'warn'，但得到 '{label}'"
            )
        else:
            assert label == "pass", (
                f"评分 {score} < 0.4 应该映射到 'pass'，但得到 '{label}'"
            )
    
    @pytest.mark.property
    @given(
        score=st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False),
    )
    @settings(max_examples=100)
    def test_property_3_equal_scores_produce_equal_labels(self, score):
        """
        属性 3：相等评分产生相等标签
        
        对于任何评分，多次调用 _score_to_label 必须产生相同的标签。
        这验证了映射函数的确定性。
        
        验证需求：2.3
        """
        checker = IntimacyChecker(threshold=0.6)
        
        # 使用相同的评分多次调用
        label1 = checker._score_to_label(score)
        label2 = checker._score_to_label(score)
        label3 = checker._score_to_label(score)
        
        assert label1 == label2 == label3, (
            f"相同评分多次调用产生了不同的标签: "
            f"score={score}, "
            f"label1={label1}, label2={label2}, label3={label3}"
        )
    
    @pytest.mark.property
    @given(
        text=st.text(min_size=1, max_size=1000),
        age=st.one_of(st.none(), st.integers(min_value=0, max_value=120)),
        gender=st.one_of(st.none(), st.text(min_size=1, max_size=10)),
        persona=st.one_of(st.none(), st.text(min_size=1, max_size=100)),
        intimacy_stage=st.one_of(st.none(), st.integers(min_value=0, max_value=10)),
        similarity=st.floats(min_value=0.95, max_value=1.0, allow_nan=False, allow_infinity=False),
        retrieved_score=st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False),
    )
    @settings(max_examples=100)
    @pytest.mark.asyncio
    async def test_property_4_vector_retrieval_priority(
        self,
        text,
        age,
        gender,
        persona,
        intimacy_stage,
        similarity,
        retrieved_score,
    ):
        """
        属性 4：向量检索优先性
        
        对于任何审核请求，如果向量库中存在相似度高于阈值（如 0.95）的历史样本，
        系统必须复用该样本的结果而不调用审核模型。
        
        验证需求：3.4, 3.6
        """
        # 创建 mock 向量库
        mock_vector_store = AsyncMock(spec=VectorStore)
        
        # 模拟检索到高相似度样本
        retrieved_sample = {
            "id": "test_sample_id",
            "similarity": similarity,
            "text": text,
            "result": {
                "score": retrieved_score,
                "label": "pass" if retrieved_score < 0.4 else "warn",
                "confidence": 0.95
            }
        }
        
        mock_vector_store.search.return_value = [retrieved_sample]
        
        # 创建 mock embedding manager - 确保返回有效的 embedding
        mock_embedding_manager = AsyncMock(spec=EmbeddingManager)
        mock_embedding_manager.generate_joint_embedding.return_value = {
            "embedding": [0.1] * 128,
            "embedding_version": "v2025_01",
            "profile_version": "v1.0",
            "profile_summary": "测试画像"
        }
        
        # 创建 mock 第三方适配器（不应该被调用）
        mock_adapter = AsyncMock(spec=ThirdPartyAdapter)
        mock_adapter.get_intimacy_score.return_value = 0.5
        
        # 创建 checker
        checker = IntimacyChecker(
            threshold=0.6,
            retrieval_threshold=0.95,
            vector_store=mock_vector_store,
            embedding_manager=mock_embedding_manager,
            third_party_adapter=mock_adapter,
            embedding_version="v2025_01"
        )
        
        # 构造上下文
        context = {
            "profile": {
                "age": age,
                "gender": gender,
                "persona": persona,
                "intimacy_stage": intimacy_stage,
            },
            "profile_version": "v1.0"
        }
        
        # 执行审核
        result = await checker.check(text, context)
        
        # 验证向量库被查询
        mock_vector_store.search.assert_called_once()
        
        # 验证 embedding_manager 被调用以生成查询 embedding
        # 注意：可能被调用一次（仅检索）或两次（检索+存储），取决于实现细节
        assert mock_embedding_manager.generate_joint_embedding.called, (
            "Embedding manager should be called for retrieval"
        )
        
        # 验证结果来自检索
        assert result["extra"]["source"] == "retrieval", (
            f"高相似度样本应该被复用，但 source={result['extra']['source']}, "
            f"similarity={similarity}, retrieved_score={retrieved_score}"
        )
        
        # 验证返回的是检索到的评分
        assert result["score"] == retrieved_score, (
            f"应该返回检索到的评分 {retrieved_score}，但得到 {result['score']}"
        )
        
        # 验证第三方 API 没有被调用（因为使用了检索结果）
        mock_adapter.get_intimacy_score.assert_not_called()
        
        # 验证结果包含相似度信息
        assert "similarity" in result["extra"], (
            "检索结果应该包含相似度信息"
        )
        assert result["extra"]["similarity"] == similarity, (
            f"相似度应该是 {similarity}，但得到 {result['extra']['similarity']}"
        )
    
    @pytest.mark.property
    @given(
        text=st.text(min_size=1, max_size=1000),
        age=st.one_of(st.none(), st.integers(min_value=0, max_value=120)),
        gender=st.one_of(st.none(), st.text(min_size=1, max_size=10)),
        persona=st.one_of(st.none(), st.text(min_size=1, max_size=100)),
        intimacy_stage=st.one_of(st.none(), st.integers(min_value=0, max_value=10)),
        similarity=st.floats(min_value=0.0, max_value=0.94, allow_nan=False, allow_infinity=False),
    )
    @settings(max_examples=100)
    @pytest.mark.asyncio
    async def test_property_4_low_similarity_triggers_computation(
        self,
        text,
        age,
        gender,
        persona,
        intimacy_stage,
        similarity,
    ):
        """
        属性 4：向量检索优先性（低相似度触发计算）
        
        对于任何审核请求，如果向量库中没有相似度高于阈值的历史样本，
        系统必须调用审核模型进行计算。
        
        验证需求：3.6
        """
        # 创建 mock 向量库
        mock_vector_store = AsyncMock(spec=VectorStore)
        
        # 模拟检索到低相似度样本（低于阈值 0.95）
        retrieved_sample = {
            "id": "test_sample_id",
            "similarity": similarity,
            "text": "不同的文本",
            "result": {
                "score": 0.5,
                "label": "warn",
                "confidence": 0.8
            }
        }
        
        mock_vector_store.search.return_value = [retrieved_sample]
        mock_vector_store.insert.return_value = "new_sample_id"
        
        # 创建 mock embedding manager
        mock_embedding_manager = AsyncMock(spec=EmbeddingManager)
        mock_embedding_manager.generate_joint_embedding.return_value = {
            "embedding": [0.2] * 128,
            "embedding_version": "v2025_01",
            "profile_version": "v1.0",
            "profile_summary": "测试画像"
        }
        
        # 创建 checker
        checker = IntimacyChecker(
            threshold=0.6,
            retrieval_threshold=0.95,
            vector_store=mock_vector_store,
            embedding_manager=mock_embedding_manager,
            embedding_version="v2025_01"
        )
        
        # 构造上下文
        context = {
            "profile": {
                "age": age,
                "gender": gender,
                "persona": persona,
                "intimacy_stage": intimacy_stage,
            },
            "profile_version": "v1.0"
        }
        
        # 执行审核
        result = await checker.check(text, context)
        
        # 验证向量库被查询
        mock_vector_store.search.assert_called_once()
        
        # 验证结果来自计算而非检索
        assert result["extra"]["source"] == "computed", (
            f"低相似度样本应该触发计算，但 source={result['extra']['source']}"
        )
        
        # 验证新样本被存入向量库
        mock_vector_store.insert.assert_called_once()
        
        # 验证结果包含评分
        assert "score" in result
        assert 0.0 <= result["score"] <= 1.0
    
    @pytest.mark.property
    @given(
        text=st.text(min_size=1, max_size=1000),
        age=st.one_of(st.none(), st.integers(min_value=0, max_value=120)),
        gender=st.one_of(st.none(), st.text(min_size=1, max_size=10)),
        persona=st.one_of(st.none(), st.text(min_size=1, max_size=100)),
        intimacy_stage=st.one_of(st.none(), st.integers(min_value=0, max_value=10)),
    )
    @settings(max_examples=100)
    @pytest.mark.asyncio
    async def test_property_4_no_retrieval_results_triggers_computation(
        self,
        text,
        age,
        gender,
        persona,
        intimacy_stage,
    ):
        """
        属性 4：向量检索优先性（无检索结果触发计算）
        
        对于任何审核请求，如果向量库中没有找到任何历史样本，
        系统必须调用审核模型进行计算。
        
        验证需求：3.6
        """
        # 创建 mock 向量库
        mock_vector_store = AsyncMock(spec=VectorStore)
        
        # 模拟检索无结果
        mock_vector_store.search.return_value = []
        mock_vector_store.insert.return_value = "new_sample_id"
        
        # 创建 mock embedding manager
        mock_embedding_manager = AsyncMock(spec=EmbeddingManager)
        mock_embedding_manager.generate_joint_embedding.return_value = {
            "embedding": [0.3] * 128,
            "embedding_version": "v2025_01",
            "profile_version": "v1.0",
            "profile_summary": "测试画像"
        }
        
        # 创建 checker
        checker = IntimacyChecker(
            threshold=0.6,
            retrieval_threshold=0.95,
            vector_store=mock_vector_store,
            embedding_manager=mock_embedding_manager,
            embedding_version="v2025_01"
        )
        
        # 构造上下文
        context = {
            "profile": {
                "age": age,
                "gender": gender,
                "persona": persona,
                "intimacy_stage": intimacy_stage,
            },
            "profile_version": "v1.0"
        }
        
        # 执行审核
        result = await checker.check(text, context)
        
        # 验证向量库被查询
        mock_vector_store.search.assert_called_once()
        
        # 验证结果来自计算
        assert result["extra"]["source"] == "computed", (
            f"无检索结果应该触发计算，但 source={result['extra']['source']}"
        )
        
        # 验证新样本被存入向量库
        mock_vector_store.insert.assert_called_once()
        
        # 验证结果格式正确
        assert "score" in result
        assert "label" in result
        assert "reason" in result
        assert "extra" in result
    
    @pytest.mark.property
    @given(
        text=st.text(min_size=1, max_size=1000),
        profile_data=st.dictionaries(
            keys=st.sampled_from(["age", "gender", "persona", "intimacy_stage"]),
            values=st.one_of(
                st.none(),
                st.integers(min_value=0, max_value=100),
                st.text(min_size=1, max_size=50),
            ),
            min_size=0,
            max_size=4,
        ),
    )
    @settings(max_examples=100)
    @pytest.mark.asyncio
    async def test_property_4_retrieval_failure_degrades_gracefully(
        self,
        text,
        profile_data,
    ):
        """
        属性 4：向量检索失败时优雅降级
        
        对于任何审核请求，如果向量库不可用或检索失败，
        系统必须降级到计算模式，不应中断审核流程。
        
        验证需求：3.4, 3.6
        """
        # 创建 mock 向量库（模拟失败）
        mock_vector_store = AsyncMock(spec=VectorStore)
        mock_vector_store.search.side_effect = Exception("Vector store unavailable")
        
        # 创建 mock embedding manager
        mock_embedding_manager = AsyncMock(spec=EmbeddingManager)
        mock_embedding_manager.generate_joint_embedding.return_value = {
            "embedding": [0.4] * 128,
            "embedding_version": "v2025_01",
            "profile_version": "v1.0",
            "profile_summary": "测试画像"
        }
        
        # 创建 checker
        checker = IntimacyChecker(
            threshold=0.6,
            retrieval_threshold=0.95,
            vector_store=mock_vector_store,
            embedding_manager=mock_embedding_manager,
            embedding_version="v2025_01"
        )
        
        # 构造上下文
        context = {
            "profile": profile_data,
            "profile_version": "v1.0"
        }
        
        # 执行审核（不应该抛出异常）
        result = await checker.check(text, context)
        
        # 验证审核成功完成
        assert result is not None
        assert "score" in result
        assert "label" in result
        
        # 验证结果来自计算（降级模式）
        assert result["extra"]["source"] == "computed", (
            f"向量库失败应该降级到计算模式，但 source={result['extra']['source']}"
        )
        
        # 验证评分在有效范围内
        assert 0.0 <= result["score"] <= 1.0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
