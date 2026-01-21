"""样本存储完整性属性测试

Feature: moderation-service, Property 5: 样本存储完整性
验证需求：3.2, 3.7
"""

import pytest
from hypothesis import given, strategies as st
from unittest.mock import AsyncMock, MagicMock

from moderation_service.infrastructure.vector_store import QdrantVectorStore


class TestSampleStorageCompleteness:
    """样本存储完整性属性测试类"""
    
    @pytest.mark.property
    @given(
        text=st.text(min_size=1, max_size=500),
        profile_version=st.text(min_size=1, max_size=20),
        raw_profile=st.dictionaries(
            keys=st.text(min_size=1, max_size=20),
            values=st.one_of(
                st.none(),
                st.integers(min_value=0, max_value=120),
                st.text(min_size=1, max_size=100),
            ),
            min_size=1,
            max_size=10,
        ),
        profile_summary=st.text(min_size=1, max_size=500),
        intimacy_score=st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False),
        label=st.sampled_from(["pass", "warn", "rewrite", "reject"]),
        confidence=st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False),
        embedding_model=st.text(min_size=1, max_size=50),
        embedding_version=st.text(min_size=1, max_size=20),
        source=st.sampled_from(["retrieval", "third_party", "local_model", "rule"]),
        sample_id=st.text(min_size=1, max_size=50),
        embedding=st.lists(
            st.floats(min_value=-1.0, max_value=1.0, allow_nan=False, allow_infinity=False),
            min_size=128,
            max_size=128,
        ),
    )
    @pytest.mark.asyncio
    async def test_property_5_all_required_fields_stored(
        self,
        text,
        profile_version,
        raw_profile,
        profile_summary,
        intimacy_score,
        label,
        confidence,
        embedding_model,
        embedding_version,
        source,
        sample_id,
        embedding,
    ):
        """
        属性 5：样本存储完整性 - 所有必需字段被存储
        
        对于任何通过审核模型计算得到的新结果，系统必须将文本、用户画像、
        embedding 和审核结果完整存入向量库。
        
        验证需求：3.2, 3.7
        """
        # 创建 mock Qdrant 客户端
        mock_client = AsyncMock()
        mock_client.upsert.return_value = None
        
        # 创建 vector store
        vector_store = QdrantVectorStore(
            client=mock_client,
            collection_name="test_collection",
            vector_size=128
        )
        
        # 构建完整的元数据
        metadata = {
            "text": text,
            "profile_version": profile_version,
            "raw_profile": raw_profile,
            "profile_summary": profile_summary,
            "intimacy_score": intimacy_score,
            "label": label,
            "confidence": confidence,
            "embedding_model": embedding_model,
            "embedding_version": embedding_version,
            "source": source,
            "sample_id": sample_id,
        }
        
        # 执行插入
        point_id = await vector_store.insert(
            embedding=embedding,
            metadata=metadata
        )
        
        # 验证：返回了有效的 point_id
        assert point_id is not None
        assert isinstance(point_id, str)
        assert len(point_id) > 0
        
        # 验证：Qdrant 客户端的 upsert 被调用
        mock_client.upsert.assert_called_once()
        call_kwargs = mock_client.upsert.call_args.kwargs
        
        # 验证：传入了 points 参数
        assert "points" in call_kwargs
        points = call_kwargs["points"]
        assert len(points) == 1
        
        # 验证：point 包含所有必需字段
        point = points[0]
        assert hasattr(point, "payload")
        payload = point.payload
        
        # 验证文本字段
        assert "text" in payload
        assert payload["text"] == text
        
        # 验证用户画像字段
        assert "profile_version" in payload
        assert payload["profile_version"] == profile_version
        
        assert "raw_profile" in payload
        assert payload["raw_profile"] == raw_profile
        
        assert "profile_summary" in payload
        assert payload["profile_summary"] == profile_summary
        
        # 验证审核结果字段
        assert "intimacy_score" in payload
        assert payload["intimacy_score"] == intimacy_score
        
        assert "label" in payload
        assert payload["label"] == label
        
        assert "confidence" in payload
        assert payload["confidence"] == confidence
        
        # 验证 embedding 元数据字段
        assert "embedding_model" in payload
        assert payload["embedding_model"] == embedding_model
        
        assert "embedding_version" in payload
        assert payload["embedding_version"] == embedding_version
        
        # 验证来源字段
        assert "source" in payload
        assert payload["source"] == source
        
        # 验证样本 ID 字段
        assert "sample_id" in payload
        assert payload["sample_id"] == sample_id
        
        # 验证 embedding 向量被正确传递
        assert hasattr(point, "vector")
        assert point.vector == embedding
    
    @pytest.mark.property
    @given(
        text=st.text(min_size=1, max_size=500),
        profile_data=st.fixed_dictionaries({
            "age": st.one_of(st.none(), st.integers(min_value=0, max_value=120)),
            "gender": st.one_of(st.none(), st.text(min_size=1, max_size=20)),
            "intimacy_stage": st.one_of(st.none(), st.integers(min_value=0, max_value=10)),
        }),
        intimacy_score=st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False),
        label=st.sampled_from(["pass", "warn", "rewrite", "reject"]),
        embedding=st.lists(
            st.floats(min_value=-1.0, max_value=1.0, allow_nan=False, allow_infinity=False),
            min_size=256,
            max_size=256,
        ),
    )
    @pytest.mark.asyncio
    async def test_property_5_profile_key_fields_extracted(
        self,
        text,
        profile_data,
        intimacy_score,
        label,
        embedding,
    ):
        """
        属性 5：用户画像关键字段被提取
        
        对于任何包含用户画像的样本，系统必须提取关键字段（age, gender, intimacy_stage）
        到 payload 顶层，以便后续过滤使用。
        
        验证需求：3.2
        """
        # 创建 mock Qdrant 客户端
        mock_client = AsyncMock()
        mock_client.upsert.return_value = None
        
        # 创建 vector store
        vector_store = QdrantVectorStore(
            client=mock_client,
            collection_name="test_collection",
            vector_size=256
        )
        
        # 构建元数据
        metadata = {
            "text": text,
            "profile_version": "v1.0",
            "raw_profile": profile_data,
            "profile_summary": "test summary",
            "intimacy_score": intimacy_score,
            "label": label,
            "confidence": 0.8,
            "embedding_model": "test-model",
            "embedding_version": "v2025_01",
            "source": "test",
            "sample_id": "test-sample-id",
        }
        
        # 执行插入
        await vector_store.insert(
            embedding=embedding,
            metadata=metadata
        )
        
        # 验证：Qdrant 客户端被调用
        mock_client.upsert.assert_called_once()
        call_kwargs = mock_client.upsert.call_args.kwargs
        points = call_kwargs["points"]
        point = points[0]
        payload = point.payload
        
        # 验证：关键字段被提取到 payload 顶层
        if profile_data.get("age") is not None:
            assert "age" in payload
            assert payload["age"] == profile_data["age"]
        
        if profile_data.get("gender") is not None:
            assert "gender" in payload
            assert payload["gender"] == profile_data["gender"]
        
        if profile_data.get("intimacy_stage") is not None:
            assert "intimacy_stage" in payload
            assert payload["intimacy_stage"] == profile_data["intimacy_stage"]
    
    @pytest.mark.property
    @given(
        num_samples=st.integers(min_value=1, max_value=10),
        embedding_dim=st.integers(min_value=64, max_value=512),
    )
    @pytest.mark.asyncio
    async def test_property_5_multiple_samples_stored_independently(
        self,
        num_samples,
        embedding_dim,
    ):
        """
        属性 5：多个样本独立存储
        
        对于任何数量的样本，每个样本必须被独立存储，拥有唯一的 ID。
        
        验证需求：3.2, 3.7
        """
        # 创建 mock Qdrant 客户端
        mock_client = AsyncMock()
        mock_client.upsert.return_value = None
        
        # 创建 vector store
        vector_store = QdrantVectorStore(
            client=mock_client,
            collection_name="test_collection",
            vector_size=embedding_dim
        )
        
        # 存储多个样本
        point_ids = []
        for i in range(num_samples):
            embedding = [0.1 * (i + 1)] * embedding_dim
            metadata = {
                "text": f"sample text {i}",
                "profile_version": "v1.0",
                "raw_profile": {"age": 20 + i},
                "profile_summary": f"summary {i}",
                "intimacy_score": 0.5 + (i * 0.05),
                "label": "pass",
                "confidence": 0.8,
                "embedding_model": "test-model",
                "embedding_version": "v2025_01",
                "source": "test",
                "sample_id": f"sample-{i}",
            }
            
            point_id = await vector_store.insert(
                embedding=embedding,
                metadata=metadata
            )
            point_ids.append(point_id)
        
        # 验证：每个样本都有唯一的 ID
        assert len(point_ids) == num_samples
        assert len(set(point_ids)) == num_samples, (
            f"样本 ID 不唯一: {point_ids}"
        )
        
        # 验证：所有 ID 都是有效的字符串
        for point_id in point_ids:
            assert isinstance(point_id, str)
            assert len(point_id) > 0
        
        # 验证：upsert 被调用了正确的次数
        assert mock_client.upsert.call_count == num_samples
    
    @pytest.mark.property
    @given(
        text=st.text(min_size=1, max_size=500),
        embedding=st.lists(
            st.floats(min_value=-1.0, max_value=1.0, allow_nan=False, allow_infinity=False),
            min_size=128,
            max_size=128,
        ),
        metadata=st.fixed_dictionaries({
            "profile_version": st.text(min_size=1, max_size=20),
            "raw_profile": st.dictionaries(
                keys=st.text(min_size=1, max_size=20),
                values=st.one_of(st.none(), st.integers(), st.text(max_size=50)),
                min_size=0,
                max_size=5,
            ),
            "profile_summary": st.text(min_size=1, max_size=200),
            "intimacy_score": st.floats(min_value=0.0, max_value=1.0),
            "label": st.sampled_from(["pass", "warn", "rewrite", "reject"]),
            "confidence": st.floats(min_value=0.0, max_value=1.0),
            "embedding_model": st.text(min_size=1, max_size=50),
            "embedding_version": st.text(min_size=1, max_size=20),
            "source": st.sampled_from(["retrieval", "third_party", "local_model", "rule"]),
            "sample_id": st.text(min_size=1, max_size=50),
        }),
    )
    @pytest.mark.asyncio
    async def test_property_5_stored_sample_retrievable(
        self,
        text,
        embedding,
        metadata,
    ):
        """
        属性 5：存储的样本可被检索
        
        对于任何存储的样本，使用相同的 embedding 进行检索时，
        必须能够找到该样本，且所有字段完整。
        
        验证需求：3.2, 3.7
        """
        # 创建 mock Qdrant 客户端
        mock_client = AsyncMock()
        
        # 模拟插入成功
        mock_client.upsert.return_value = None
        
        # 创建 vector store
        vector_store = QdrantVectorStore(
            client=mock_client,
            collection_name="test_collection",
            vector_size=128
        )
        
        # 添加 text 到 metadata
        full_metadata = {
            "text": text,
            **metadata
        }
        
        # 执行插入
        point_id = await vector_store.insert(
            embedding=embedding,
            metadata=full_metadata
        )
        
        # 验证插入被调用
        mock_client.upsert.assert_called_once()
        call_kwargs = mock_client.upsert.call_args.kwargs
        points = call_kwargs["points"]
        stored_point = points[0]
        
        # 模拟检索：返回刚才存储的样本
        mock_search_result = MagicMock()
        mock_search_result.id = point_id
        mock_search_result.score = 1.0  # 完全匹配
        mock_search_result.payload = stored_point.payload
        
        mock_client.search.return_value = [mock_search_result]
        
        # 执行检索
        results = await vector_store.search(
            query_embedding=embedding,
            top_k=1,
            filters={"embedding_version": metadata["embedding_version"]}
        )
        
        # 验证：能够检索到样本
        assert len(results) > 0
        result = results[0]
        
        # 验证：所有字段完整
        assert result["text"] == text
        assert result["profile_version"] == metadata["profile_version"]
        assert result["raw_profile"] == metadata["raw_profile"]
        assert result["profile_summary"] == metadata["profile_summary"]
        assert result["result"]["score"] == metadata["intimacy_score"]
        assert result["result"]["label"] == metadata["label"]
        assert result["result"]["confidence"] == metadata["confidence"]
        assert result["result"]["source"] == metadata["source"]
        assert result["embedding_version"] == metadata["embedding_version"]
        assert result["metadata"]["embedding_model"] == metadata["embedding_model"]
        assert result["metadata"]["sample_id"] == metadata["sample_id"]
    
    @pytest.mark.property
    @given(
        text=st.text(min_size=1, max_size=500),
        embedding=st.lists(
            st.floats(min_value=-1.0, max_value=1.0, allow_nan=False, allow_infinity=False),
            min_size=128,
            max_size=128,
        ),
    )
    @pytest.mark.asyncio
    async def test_property_5_empty_profile_handled(
        self,
        text,
        embedding,
    ):
        """
        属性 5：空画像被正确处理
        
        对于任何包含空用户画像的样本，系统必须能够正确存储，
        不会因为缺少画像字段而失败。
        
        验证需求：3.2
        """
        # 创建 mock Qdrant 客户端
        mock_client = AsyncMock()
        mock_client.upsert.return_value = None
        
        # 创建 vector store
        vector_store = QdrantVectorStore(
            client=mock_client,
            collection_name="test_collection",
            vector_size=128
        )
        
        # 构建包含空画像的元数据
        metadata = {
            "text": text,
            "profile_version": "v1.0",
            "raw_profile": {},  # 空画像
            "profile_summary": "",
            "intimacy_score": 0.5,
            "label": "pass",
            "confidence": 0.8,
            "embedding_model": "test-model",
            "embedding_version": "v2025_01",
            "source": "test",
            "sample_id": "test-sample-id",
        }
        
        # 执行插入 - 不应该抛出异常
        point_id = await vector_store.insert(
            embedding=embedding,
            metadata=metadata
        )
        
        # 验证：插入成功
        assert point_id is not None
        assert isinstance(point_id, str)
        
        # 验证：Qdrant 客户端被调用
        mock_client.upsert.assert_called_once()
        call_kwargs = mock_client.upsert.call_args.kwargs
        points = call_kwargs["points"]
        point = points[0]
        payload = point.payload
        
        # 验证：空画像被正确存储
        assert "raw_profile" in payload
        assert payload["raw_profile"] == {}
        
        # 验证：关键字段不存在或为 None（因为画像为空）
        # 这些字段可能不在 payload 中，或者为 None
        age = payload.get("age")
        gender = payload.get("gender")
        intimacy_stage = payload.get("intimacy_stage")
        
        # 空画像的情况下，这些字段应该是 None 或不存在
        assert age is None or "age" not in payload
        assert gender is None or "gender" not in payload
        assert intimacy_stage is None or "intimacy_stage" not in payload
    
    @pytest.mark.property
    @given(
        text=st.text(min_size=1, max_size=500),
        embedding_version=st.text(min_size=1, max_size=20),
        embedding=st.lists(
            st.floats(min_value=-1.0, max_value=1.0, allow_nan=False, allow_infinity=False),
            min_size=128,
            max_size=128,
        ),
    )
    @pytest.mark.asyncio
    async def test_property_5_embedding_version_always_stored(
        self,
        text,
        embedding_version,
        embedding,
    ):
        """
        属性 5：Embedding 版本总是被存储
        
        对于任何样本，embedding_version 字段必须被存储，
        以支持版本隔离检索。
        
        验证需求：3.2, 3.7
        """
        # 创建 mock Qdrant 客户端
        mock_client = AsyncMock()
        mock_client.upsert.return_value = None
        
        # 创建 vector store
        vector_store = QdrantVectorStore(
            client=mock_client,
            collection_name="test_collection",
            vector_size=128
        )
        
        # 构建元数据
        metadata = {
            "text": text,
            "profile_version": "v1.0",
            "raw_profile": {},
            "profile_summary": "test",
            "intimacy_score": 0.5,
            "label": "pass",
            "confidence": 0.8,
            "embedding_model": "test-model",
            "embedding_version": embedding_version,
            "source": "test",
            "sample_id": "test-id",
        }
        
        # 执行插入
        await vector_store.insert(
            embedding=embedding,
            metadata=metadata
        )
        
        # 验证：Qdrant 客户端被调用
        mock_client.upsert.assert_called_once()
        call_kwargs = mock_client.upsert.call_args.kwargs
        points = call_kwargs["points"]
        point = points[0]
        payload = point.payload
        
        # 验证：embedding_version 被存储
        assert "embedding_version" in payload
        assert payload["embedding_version"] == embedding_version
        
        # 验证：embedding_version 不为空
        assert len(payload["embedding_version"]) > 0
    
    @pytest.mark.property
    @given(
        text=st.text(min_size=1, max_size=500),
        source=st.sampled_from(["retrieval", "third_party", "local_model", "rule"]),
        embedding=st.lists(
            st.floats(min_value=-1.0, max_value=1.0, allow_nan=False, allow_infinity=False),
            min_size=128,
            max_size=128,
        ),
    )
    @pytest.mark.asyncio
    async def test_property_5_source_field_preserved(
        self,
        text,
        source,
        embedding,
    ):
        """
        属性 5：来源字段被保留
        
        对于任何样本，source 字段必须被正确存储，
        以便追溯审核结果的来源。
        
        验证需求：3.2, 3.7
        """
        # 创建 mock Qdrant 客户端
        mock_client = AsyncMock()
        mock_client.upsert.return_value = None
        
        # 创建 vector store
        vector_store = QdrantVectorStore(
            client=mock_client,
            collection_name="test_collection",
            vector_size=128
        )
        
        # 构建元数据
        metadata = {
            "text": text,
            "profile_version": "v1.0",
            "raw_profile": {},
            "profile_summary": "test",
            "intimacy_score": 0.5,
            "label": "pass",
            "confidence": 0.8,
            "embedding_model": "test-model",
            "embedding_version": "v2025_01",
            "source": source,
            "sample_id": "test-id",
        }
        
        # 执行插入
        await vector_store.insert(
            embedding=embedding,
            metadata=metadata
        )
        
        # 验证：Qdrant 客户端被调用
        mock_client.upsert.assert_called_once()
        call_kwargs = mock_client.upsert.call_args.kwargs
        points = call_kwargs["points"]
        point = points[0]
        payload = point.payload
        
        # 验证：source 字段被存储
        assert "source" in payload
        assert payload["source"] == source
        
        # 验证：source 是有效值
        assert source in ["retrieval", "third_party", "local_model", "rule"]
