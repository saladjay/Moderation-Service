"""元数据记录完整性属性测试

Feature: moderation-service, Property 16: 元数据记录完整性
验证需求：3.5, 6.1, 10.5, 10.6
"""

import pytest
from hypothesis import given, strategies as st, settings
from unittest.mock import AsyncMock, MagicMock

from moderation_service.plugins.intimacy import IntimacyChecker
from moderation_service.infrastructure.vector_store import VectorStore
from moderation_service.infrastructure.cache import CacheLayer
from moderation_service.infrastructure.adapters import ThirdPartyAdapter
from moderation_service.core.profile import EmbeddingManager, ProfileSummaryBuilder


class TestMetadataRecordingProperties:
    """元数据记录完整性属性测试类"""
    
    @pytest.mark.property
    @given(
        text=st.text(min_size=1, max_size=1000),
        profile_data=st.fixed_dictionaries({
            "age": st.one_of(st.none(), st.integers(min_value=0, max_value=120)),
            "gender": st.one_of(st.none(), st.text(min_size=1, max_size=20)),
            "persona": st.one_of(st.none(), st.text(min_size=1, max_size=100)),
            "intimacy_stage": st.one_of(st.none(), st.integers(min_value=0, max_value=10)),
        }),
        source=st.sampled_from(["retrieval", "third_party", "local_model", "rule", "computed"]),
    )
    @settings(max_examples=100)
    @pytest.mark.asyncio
    async def test_property_16_source_field_always_recorded(
        self,
        text,
        profile_data,
        source,
    ):
        """
        属性 16：source 字段总是被记录
        
        对于任何审核样本，系统必须记录 source 字段（标识结果来源）。
        source 必须是以下值之一：retrieval、third_party、local_model、rule、computed
        
        验证需求：3.5, 10.5
        """
        # 创建 mock 向量库
        mock_vector_store = AsyncMock(spec=VectorStore)
        mock_vector_store.search.return_value = []
        mock_vector_store.insert.return_value = "test_sample_id"
        
        # 创建 mock embedding manager
        mock_embedding_manager = AsyncMock(spec=EmbeddingManager)
        mock_embedding_manager.generate_joint_embedding.return_value = {
            "embedding": [0.1] * 128,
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
        
        # 执行审核
        result = await checker.check(text, context)
        
        # 验证：结果包含 source 字段
        assert "extra" in result, "结果必须包含 extra 字段"
        assert "source" in result["extra"], "extra 必须包含 source 字段"
        
        # 验证：source 是有效值
        valid_sources = ["retrieval", "third_party", "local_model", "rule", "computed"]
        assert result["extra"]["source"] in valid_sources, (
            f"source 必须是有效值之一，但得到: {result['extra']['source']}"
        )
        
        # 验证：source 不为空
        assert result["extra"]["source"], "source 不能为空字符串"
        
        # 验证：如果向量库被调用插入，metadata 包含 source
        if mock_vector_store.insert.called:
            call_kwargs = mock_vector_store.insert.call_args.kwargs
            metadata = call_kwargs["metadata"]
            assert "source" in metadata, "存储的 metadata 必须包含 source 字段"
            assert metadata["source"] in valid_sources, (
                f"存储的 source 必须是有效值，但得到: {metadata['source']}"
            )

    
    @pytest.mark.property
    @given(
        text=st.text(min_size=1, max_size=1000),
        profile_data=st.fixed_dictionaries({
            "age": st.one_of(st.none(), st.integers(min_value=0, max_value=120)),
            "gender": st.one_of(st.none(), st.text(min_size=1, max_size=20)),
            "persona": st.one_of(st.none(), st.text(min_size=1, max_size=100)),
            "intimacy_stage": st.one_of(st.none(), st.integers(min_value=0, max_value=10)),
        }),
    )
    @settings(max_examples=100)
    @pytest.mark.asyncio
    async def test_property_16_confidence_field_always_recorded(
        self,
        text,
        profile_data,
    ):
        """
        属性 16：confidence 字段总是被记录
        
        对于任何审核样本，系统必须记录 confidence 字段（标识置信度）。
        confidence 必须在 0 到 1 之间。
        
        验证需求：10.6
        """
        # 创建 mock 向量库
        mock_vector_store = AsyncMock(spec=VectorStore)
        mock_vector_store.search.return_value = []
        mock_vector_store.insert.return_value = "test_sample_id"
        
        # 创建 mock embedding manager
        mock_embedding_manager = AsyncMock(spec=EmbeddingManager)
        mock_embedding_manager.generate_joint_embedding.return_value = {
            "embedding": [0.1] * 128,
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
        
        # 执行审核
        result = await checker.check(text, context)
        
        # 验证：结果包含 confidence 字段
        assert "extra" in result, "结果必须包含 extra 字段"
        assert "confidence" in result["extra"], "extra 必须包含 confidence 字段"
        
        # 验证：confidence 在 0 到 1 之间
        confidence = result["extra"]["confidence"]
        assert isinstance(confidence, (int, float)), (
            f"confidence 必须是数字类型，但得到: {type(confidence)}"
        )
        assert 0.0 <= confidence <= 1.0, (
            f"confidence 必须在 [0, 1] 范围内，但得到: {confidence}"
        )
        
        # 验证：如果向量库被调用插入，metadata 包含 confidence
        if mock_vector_store.insert.called:
            call_kwargs = mock_vector_store.insert.call_args.kwargs
            metadata = call_kwargs["metadata"]
            assert "confidence" in metadata, "存储的 metadata 必须包含 confidence 字段"
            assert 0.0 <= metadata["confidence"] <= 1.0, (
                f"存储的 confidence 必须在 [0, 1] 范围内，但得到: {metadata['confidence']}"
            )

    
    @pytest.mark.property
    @given(
        text=st.text(min_size=1, max_size=1000),
        profile_data=st.fixed_dictionaries({
            "age": st.one_of(st.none(), st.integers(min_value=0, max_value=120)),
            "gender": st.one_of(st.none(), st.text(min_size=1, max_size=20)),
            "persona": st.one_of(st.none(), st.text(min_size=1, max_size=100)),
            "intimacy_stage": st.one_of(st.none(), st.integers(min_value=0, max_value=10)),
        }),
        embedding_model=st.text(min_size=1, max_size=50),
        embedding_version=st.text(min_size=1, max_size=20),
        profile_version=st.text(min_size=1, max_size=20),
    )
    @settings(max_examples=100)
    @pytest.mark.asyncio
    async def test_property_16_embedding_metadata_always_recorded(
        self,
        text,
        profile_data,
        embedding_model,
        embedding_version,
        profile_version,
    ):
        """
        属性 16：embedding 元数据总是被记录
        
        对于任何审核样本，系统必须记录 embedding_model、embedding_version 和 profile_version。
        这些字段对于版本管理和追溯至关重要。
        
        验证需求：6.1
        """
        # 创建 mock 向量库
        mock_vector_store = AsyncMock(spec=VectorStore)
        mock_vector_store.search.return_value = []
        mock_vector_store.insert.return_value = "test_sample_id"
        
        # 创建 mock embedding manager
        mock_embedding_manager = AsyncMock(spec=EmbeddingManager)
        mock_embedding_manager.generate_joint_embedding.return_value = {
            "embedding": [0.1] * 128,
            "embedding_version": embedding_version,
            "profile_version": profile_version,
            "profile_summary": "测试画像"
        }
        
        # 创建 checker
        checker = IntimacyChecker(
            threshold=0.6,
            retrieval_threshold=0.95,
            vector_store=mock_vector_store,
            embedding_manager=mock_embedding_manager,
            embedding_version=embedding_version
        )
        
        # 构造上下文
        context = {
            "profile": profile_data,
            "profile_version": profile_version
        }
        
        # 执行审核
        result = await checker.check(text, context)
        
        # 验证：如果向量库被调用插入，metadata 包含所有必需的 embedding 元数据
        if mock_vector_store.insert.called:
            call_kwargs = mock_vector_store.insert.call_args.kwargs
            metadata = call_kwargs["metadata"]
            
            # 验证 embedding_model
            assert "embedding_model" in metadata, "metadata 必须包含 embedding_model 字段"
            assert metadata["embedding_model"], "embedding_model 不能为空"
            assert isinstance(metadata["embedding_model"], str), (
                f"embedding_model 必须是字符串，但得到: {type(metadata['embedding_model'])}"
            )
            
            # 验证 embedding_version
            assert "embedding_version" in metadata, "metadata 必须包含 embedding_version 字段"
            assert metadata["embedding_version"], "embedding_version 不能为空"
            assert isinstance(metadata["embedding_version"], str), (
                f"embedding_version 必须是字符串，但得到: {type(metadata['embedding_version'])}"
            )
            assert metadata["embedding_version"] == embedding_version, (
                f"存储的 embedding_version 应该是 {embedding_version}，但得到: {metadata['embedding_version']}"
            )
            
            # 验证 profile_version
            assert "profile_version" in metadata, "metadata 必须包含 profile_version 字段"
            assert metadata["profile_version"], "profile_version 不能为空"
            assert isinstance(metadata["profile_version"], str), (
                f"profile_version 必须是字符串，但得到: {type(metadata['profile_version'])}"
            )
            assert metadata["profile_version"] == profile_version, (
                f"存储的 profile_version 应该是 {profile_version}，但得到: {metadata['profile_version']}"
            )

    
    @pytest.mark.property
    @given(
        text=st.text(min_size=1, max_size=1000),
        profile_data=st.fixed_dictionaries({
            "age": st.one_of(st.none(), st.integers(min_value=0, max_value=120)),
            "gender": st.one_of(st.none(), st.text(min_size=1, max_size=20)),
            "persona": st.one_of(st.none(), st.text(min_size=1, max_size=100)),
            "intimacy_stage": st.one_of(st.none(), st.integers(min_value=0, max_value=10)),
        }),
        similarity=st.floats(min_value=0.95, max_value=1.0, allow_nan=False, allow_infinity=False),
        retrieved_score=st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False),
        retrieved_confidence=st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False),
    )
    @settings(max_examples=100)
    @pytest.mark.asyncio
    async def test_property_16_retrieval_source_marked_correctly(
        self,
        text,
        profile_data,
        similarity,
        retrieved_score,
        retrieved_confidence,
    ):
        """
        属性 16：检索结果的 source 正确标记为 retrieval
        
        对于任何从向量库检索到的高相似度样本，系统必须将 source 标记为 "retrieval"。
        
        验证需求：3.5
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
                "confidence": retrieved_confidence
            }
        }
        
        mock_vector_store.search.return_value = [retrieved_sample]
        
        # 创建 mock embedding manager
        mock_embedding_manager = AsyncMock(spec=EmbeddingManager)
        mock_embedding_manager.generate_joint_embedding.return_value = {
            "embedding": [0.1] * 128,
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
        
        # 执行审核
        result = await checker.check(text, context)
        
        # 验证：source 被标记为 retrieval
        assert result["extra"]["source"] == "retrieval", (
            f"检索到的高相似度样本的 source 应该是 'retrieval'，但得到: {result['extra']['source']}"
        )
        
        # 验证：结果包含相似度信息
        assert "similarity" in result["extra"], "检索结果必须包含 similarity 字段"
        assert result["extra"]["similarity"] == similarity, (
            f"相似度应该是 {similarity}，但得到: {result['extra']['similarity']}"
        )
        
        # 验证：confidence 被保留
        assert "confidence" in result["extra"], "检索结果必须包含 confidence 字段"
        assert result["extra"]["confidence"] == retrieved_confidence, (
            f"confidence 应该是 {retrieved_confidence}，但得到: {result['extra']['confidence']}"
        )

    
    @pytest.mark.property
    @given(
        text=st.text(min_size=1, max_size=1000),
        profile_data=st.fixed_dictionaries({
            "age": st.one_of(st.none(), st.integers(min_value=0, max_value=120)),
            "gender": st.one_of(st.none(), st.text(min_size=1, max_size=20)),
            "persona": st.one_of(st.none(), st.text(min_size=1, max_size=100)),
            "intimacy_stage": st.one_of(st.none(), st.integers(min_value=0, max_value=10)),
        }),
        third_party_score=st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False),
    )
    @settings(max_examples=100)
    @pytest.mark.asyncio
    async def test_property_16_computed_source_includes_all_metadata(
        self,
        text,
        profile_data,
        third_party_score,
    ):
        """
        属性 16：计算结果包含完整的元数据
        
        对于任何通过计算得到的审核结果，系统必须记录完整的元数据，
        包括 source、confidence、embedding_model、embedding_version 和 profile_version。
        
        验证需求：3.5, 6.1, 10.5, 10.6
        """
        # 创建 mock 向量库
        mock_vector_store = AsyncMock(spec=VectorStore)
        mock_vector_store.search.return_value = []  # 无检索结果，触发计算
        mock_vector_store.insert.return_value = "test_sample_id"
        
        # 创建 mock embedding manager
        mock_embedding_manager = AsyncMock(spec=EmbeddingManager)
        mock_embedding_manager.generate_joint_embedding.return_value = {
            "embedding": [0.1] * 128,
            "embedding_version": "v2025_01",
            "profile_version": "v1.0",
            "profile_summary": "测试画像"
        }
        
        # 创建 mock 第三方适配器
        mock_adapter = AsyncMock(spec=ThirdPartyAdapter)
        mock_adapter.get_intimacy_score.return_value = third_party_score
        mock_adapter.provider = "test_provider"
        mock_adapter.model_version = "v1.0"
        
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
            "profile": profile_data,
            "profile_version": "v1.0"
        }
        
        # 执行审核
        result = await checker.check(text, context)
        
        # 验证：source 是 computed
        assert result["extra"]["source"] == "computed", (
            f"计算结果的 source 应该是 'computed'，但得到: {result['extra']['source']}"
        )
        
        # 验证：confidence 存在且有效
        assert "confidence" in result["extra"], "计算结果必须包含 confidence 字段"
        assert 0.0 <= result["extra"]["confidence"] <= 1.0, (
            f"confidence 必须在 [0, 1] 范围内，但得到: {result['extra']['confidence']}"
        )
        
        # 验证：如果向量库被调用插入，所有元数据字段都存在
        if mock_vector_store.insert.called:
            call_kwargs = mock_vector_store.insert.call_args.kwargs
            metadata = call_kwargs["metadata"]
            
            # 必需字段列表
            required_fields = [
                "text",
                "profile_version",
                "raw_profile",
                "profile_summary",
                "intimacy_score",
                "label",
                "confidence",
                "embedding_model",
                "embedding_version",
                "source",
            ]
            
            for field in required_fields:
                assert field in metadata, (
                    f"存储的 metadata 必须包含 {field} 字段"
                )
            
            # 验证字段值的有效性
            assert metadata["text"] == text
            assert metadata["profile_version"] == "v1.0"
            assert metadata["raw_profile"] == profile_data
            assert 0.0 <= metadata["intimacy_score"] <= 1.0
            assert metadata["label"] in ["pass", "warn", "rewrite", "reject"]
            assert 0.0 <= metadata["confidence"] <= 1.0
            assert metadata["embedding_model"]  # 不为空
            assert metadata["embedding_version"] == "v2025_01"
            assert metadata["source"] == "computed"

    
    @pytest.mark.property
    @given(
        text=st.text(min_size=1, max_size=1000),
        profile_data=st.fixed_dictionaries({
            "age": st.one_of(st.none(), st.integers(min_value=0, max_value=120)),
            "gender": st.one_of(st.none(), st.text(min_size=1, max_size=20)),
            "persona": st.one_of(st.none(), st.text(min_size=1, max_size=100)),
            "intimacy_stage": st.one_of(st.none(), st.integers(min_value=0, max_value=10)),
        }),
    )
    @settings(max_examples=100)
    @pytest.mark.asyncio
    async def test_property_16_metadata_consistency_across_storage(
        self,
        text,
        profile_data,
    ):
        """
        属性 16：元数据在存储过程中保持一致
        
        对于任何审核样本，存储到向量库的元数据必须与审核结果中的元数据一致。
        
        验证需求：3.5, 6.1, 10.5, 10.6
        """
        # 创建 mock 向量库
        mock_vector_store = AsyncMock(spec=VectorStore)
        mock_vector_store.search.return_value = []
        mock_vector_store.insert.return_value = "test_sample_id"
        
        # 创建 mock embedding manager
        mock_embedding_manager = AsyncMock(spec=EmbeddingManager)
        mock_embedding_manager.generate_joint_embedding.return_value = {
            "embedding": [0.1] * 128,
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
        
        # 执行审核
        result = await checker.check(text, context)
        
        # 验证：向量库被调用插入
        assert mock_vector_store.insert.called, "向量库应该被调用以存储样本"
        
        # 获取存储的元数据
        call_kwargs = mock_vector_store.insert.call_args.kwargs
        stored_metadata = call_kwargs["metadata"]
        
        # 验证：存储的 source 与结果中的 source 一致
        assert stored_metadata["source"] == result["extra"]["source"], (
            f"存储的 source ({stored_metadata['source']}) 应该与结果中的 source ({result['extra']['source']}) 一致"
        )
        
        # 验证：存储的 confidence 与结果中的 confidence 一致
        assert stored_metadata["confidence"] == result["extra"]["confidence"], (
            f"存储的 confidence ({stored_metadata['confidence']}) 应该与结果中的 confidence ({result['extra']['confidence']}) 一致"
        )
        
        # 验证：存储的 intimacy_score 与结果中的 score 一致
        assert stored_metadata["intimacy_score"] == result["score"], (
            f"存储的 intimacy_score ({stored_metadata['intimacy_score']}) 应该与结果中的 score ({result['score']}) 一致"
        )
        
        # 验证：存储的 label 与结果中的 label 一致
        assert stored_metadata["label"] == result["label"], (
            f"存储的 label ({stored_metadata['label']}) 应该与结果中的 label ({result['label']}) 一致"
        )
        
        # 验证：存储的 text 与输入的 text 一致
        assert stored_metadata["text"] == text, (
            f"存储的 text 应该与输入的 text 一致"
        )
        
        # 验证：存储的 profile_version 与上下文中的 profile_version 一致
        assert stored_metadata["profile_version"] == context["profile_version"], (
            f"存储的 profile_version ({stored_metadata['profile_version']}) 应该与上下文中的 profile_version ({context['profile_version']}) 一致"
        )
        
        # 验证：存储的 raw_profile 与上下文中的 profile 一致
        assert stored_metadata["raw_profile"] == profile_data, (
            f"存储的 raw_profile 应该与上下文中的 profile 一致"
        )


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
