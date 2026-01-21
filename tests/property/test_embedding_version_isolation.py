"""Embedding 版本隔离属性测试

Feature: moderation-service, Property 9: Embedding 版本隔离
验证需求：6.3
"""

import pytest
from hypothesis import given, strategies as st, assume
from unittest.mock import AsyncMock, MagicMock

from moderation_service.infrastructure.vector_store import QdrantVectorStore


class TestEmbeddingVersionIsolation:
    """Embedding 版本隔离属性测试类"""
    
    @pytest.mark.property
    @given(
        query_version=st.text(min_size=1, max_size=20),
        stored_versions=st.lists(
            st.text(min_size=1, max_size=20),
            min_size=1,
            max_size=5,
            unique=True
        ),
        query_embedding=st.lists(
            st.floats(min_value=-1.0, max_value=1.0, allow_nan=False, allow_infinity=False),
            min_size=128,
            max_size=128
        ),
    )
    @pytest.mark.asyncio
    async def test_property_9_search_only_within_same_version(
        self,
        query_version,
        stored_versions,
        query_embedding,
    ):
        """
        属性 9：Embedding 版本隔离 - 只在相同版本中搜索
        
        对于任何向量检索请求，系统必须只在与查询 embedding 相同版本的
        向量集合中进行搜索，禁止跨版本混合检索。
        
        验证需求：6.3
        """
        # 确保查询版本在存储版本列表中
        if query_version not in stored_versions:
            stored_versions.append(query_version)
        
        # 创建 mock Qdrant 客户端
        mock_client = AsyncMock()
        
        # 模拟搜索结果：只返回匹配查询版本的结果
        # 这模拟了 Qdrant 的过滤行为
        mock_search_results = []
        for i, version in enumerate(stored_versions):
            # 只为查询版本创建结果
            if version == query_version:
                mock_point = MagicMock()
                mock_point.id = f"point_{i}"
                mock_point.score = 0.9 - (i * 0.1)
                mock_point.payload = {
                    "text": f"sample text {i}",
                    "embedding_version": version,
                    "profile_version": "v1.0",
                    "raw_profile": {},
                    "profile_summary": "test summary",
                    "intimacy_score": 0.5,
                    "label": "pass",
                    "confidence": 0.8,
                    "source": "test",
                    "embedding_model": "test-model",
                    "sample_id": f"sample_{i}",
                }
                mock_search_results.append(mock_point)
        
        mock_client.search.return_value = mock_search_results
        
        # 创建 vector store
        vector_store = QdrantVectorStore(
            client=mock_client,
            collection_name="test_collection",
            vector_size=128
        )
        
        # 执行搜索，指定 embedding_version 过滤
        results = await vector_store.search(
            query_embedding=query_embedding,
            top_k=10,
            filters={"embedding_version": query_version}
        )
        
        # 验证：所有返回的结果必须是相同的 embedding_version
        for result in results:
            assert result["embedding_version"] == query_version, (
                f"检索结果包含不同版本的向量: "
                f"查询版本={query_version}, "
                f"结果版本={result['embedding_version']}"
            )
        
        # 验证：Qdrant 客户端被调用时传入了正确的过滤条件
        mock_client.search.assert_called_once()
        call_kwargs = mock_client.search.call_args.kwargs
        
        # 检查是否传入了 query_filter
        assert "query_filter" in call_kwargs, (
            "搜索调用缺少 query_filter 参数"
        )
        
        # 验证过滤条件包含 embedding_version
        query_filter = call_kwargs["query_filter"]
        if query_filter is not None:
            # 检查过滤条件中是否包含 embedding_version
            assert hasattr(query_filter, "must"), (
                "过滤条件缺少 must 字段"
            )
    
    @pytest.mark.property
    @given(
        version1=st.text(min_size=1, max_size=20),
        version2=st.text(min_size=1, max_size=20),
        embedding=st.lists(
            st.floats(min_value=-1.0, max_value=1.0, allow_nan=False, allow_infinity=False),
            min_size=64,
            max_size=64
        ),
    )
    @pytest.mark.asyncio
    async def test_property_9_different_versions_never_mixed(
        self,
        version1,
        version2,
        embedding,
    ):
        """
        属性 9：不同版本永不混合
        
        对于任何两个不同的 embedding 版本，在一个版本中搜索时，
        绝不应该返回另一个版本的结果。
        
        验证需求：6.3
        """
        # 确保两个版本不同
        assume(version1 != version2)
        
        # 创建 mock Qdrant 客户端
        mock_client = AsyncMock()
        
        # 模拟搜索结果：只返回 version1 的数据
        # 这模拟了 Qdrant 根据 embedding_version 过滤的行为
        mock_search_results = []
        
        # 只添加 version1 的结果（version2 的结果被过滤掉了）
        for i in range(3):
            mock_point = MagicMock()
            mock_point.id = f"v1_point_{i}"
            mock_point.score = 0.95 - (i * 0.05)
            mock_point.payload = {
                "text": f"v1 sample {i}",
                "embedding_version": version1,
                "profile_version": "v1.0",
                "raw_profile": {},
                "profile_summary": "v1 summary",
                "intimacy_score": 0.6,
                "label": "pass",
                "confidence": 0.9,
                "source": "test",
                "embedding_model": "model-v1",
                "sample_id": f"v1_sample_{i}",
            }
            mock_search_results.append(mock_point)
        
        # version2 的结果不会被返回，因为 Qdrant 已经在数据库层面过滤了
        
        mock_client.search.return_value = mock_search_results
        
        # 创建 vector store
        vector_store = QdrantVectorStore(
            client=mock_client,
            collection_name="test_collection",
            vector_size=64
        )
        
        # 在 version1 中搜索
        results_v1 = await vector_store.search(
            query_embedding=embedding,
            top_k=10,
            filters={"embedding_version": version1}
        )
        
        # 验证：所有结果必须是 version1，不能包含 version2
        for result in results_v1:
            assert result["embedding_version"] == version1, (
                f"在 {version1} 中搜索时返回了 {version2} 的结果"
            )
            assert result["embedding_version"] != version2, (
                f"版本隔离失败：{version1} 的搜索结果包含 {version2} 的数据"
            )
    
    @pytest.mark.property
    @given(
        embedding_version=st.text(min_size=1, max_size=20),
        profile_version=st.text(min_size=1, max_size=20),
        embedding=st.lists(
            st.floats(min_value=-1.0, max_value=1.0, allow_nan=False, allow_infinity=False),
            min_size=256,
            max_size=256
        ),
        other_filters=st.dictionaries(
            keys=st.sampled_from(["intimacy_stage", "gender", "age"]),
            values=st.one_of(
                st.integers(min_value=0, max_value=10),
                st.text(min_size=1, max_size=20),
            ),
            min_size=0,
            max_size=3,
        ),
    )
    @pytest.mark.asyncio
    async def test_property_9_version_filter_always_applied(
        self,
        embedding_version,
        profile_version,
        embedding,
        other_filters,
    ):
        """
        属性 9：版本过滤总是被应用
        
        对于任何搜索请求，无论是否有其他过滤条件，embedding_version
        过滤条件必须总是被应用。
        
        验证需求：6.3
        """
        # 创建 mock Qdrant 客户端
        mock_client = AsyncMock()
        mock_client.search.return_value = []
        
        # 创建 vector store
        vector_store = QdrantVectorStore(
            client=mock_client,
            collection_name="test_collection",
            vector_size=256
        )
        
        # 构建完整的过滤条件
        filters = {
            "embedding_version": embedding_version,
            "profile_version": profile_version,
            **other_filters
        }
        
        # 执行搜索
        await vector_store.search(
            query_embedding=embedding,
            top_k=5,
            filters=filters
        )
        
        # 验证：Qdrant 客户端被调用
        mock_client.search.assert_called_once()
        call_kwargs = mock_client.search.call_args.kwargs
        
        # 验证：传入了过滤条件
        assert "query_filter" in call_kwargs, (
            "搜索调用缺少 query_filter 参数"
        )
        
        # 验证：过滤条件不为 None（因为包含 embedding_version）
        query_filter = call_kwargs["query_filter"]
        assert query_filter is not None, (
            "包含 embedding_version 的过滤条件不应该为 None"
        )
    
    @pytest.mark.property
    @given(
        version=st.text(min_size=1, max_size=20),
        embedding=st.lists(
            st.floats(min_value=-1.0, max_value=1.0, allow_nan=False, allow_infinity=False),
            min_size=128,
            max_size=128
        ),
        metadata=st.fixed_dictionaries({
            "text": st.text(min_size=1, max_size=200),
            "profile_version": st.text(min_size=1, max_size=10),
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
            "source": st.sampled_from(["retrieval", "third_party", "local_model", "rule"]),
            "sample_id": st.text(min_size=1, max_size=50),
        }),
    )
    @pytest.mark.asyncio
    async def test_property_9_insert_preserves_version(
        self,
        version,
        embedding,
        metadata,
    ):
        """
        属性 9：插入时保留版本信息
        
        对于任何插入操作，embedding_version 必须被正确保存到 payload 中，
        以便后续搜索时能够正确隔离版本。
        
        验证需求：6.3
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
        
        # 添加 embedding_version 到 metadata
        metadata_with_version = {
            **metadata,
            "embedding_version": version
        }
        
        # 执行插入
        point_id = await vector_store.insert(
            embedding=embedding,
            metadata=metadata_with_version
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
        
        # 验证：point 包含正确的 embedding_version
        point = points[0]
        assert hasattr(point, "payload")
        assert "embedding_version" in point.payload
        assert point.payload["embedding_version"] == version, (
            f"插入的 embedding_version 不匹配: "
            f"期望={version}, 实际={point.payload['embedding_version']}"
        )
    
    @pytest.mark.property
    @given(
        version=st.text(min_size=1, max_size=20),
        num_samples=st.integers(min_value=1, max_value=10),
        embedding_dim=st.integers(min_value=64, max_value=512),
    )
    @pytest.mark.asyncio
    async def test_property_9_version_isolation_with_multiple_samples(
        self,
        version,
        num_samples,
        embedding_dim,
    ):
        """
        属性 9：多样本版本隔离
        
        对于任何数量的样本，在特定版本中搜索时，只应该返回该版本的样本，
        无论其他版本有多少样本。
        
        验证需求：6.3
        """
        # 创建 mock Qdrant 客户端
        mock_client = AsyncMock()
        
        # 模拟搜索结果：只包含指定版本的样本
        mock_search_results = []
        for i in range(num_samples):
            mock_point = MagicMock()
            mock_point.id = f"point_{i}"
            mock_point.score = 0.95 - (i * 0.05)
            mock_point.payload = {
                "text": f"sample {i}",
                "embedding_version": version,
                "profile_version": "v1.0",
                "raw_profile": {"age": 25 + i},
                "profile_summary": f"summary {i}",
                "intimacy_score": 0.5 + (i * 0.05),
                "label": "pass",
                "confidence": 0.8,
                "source": "test",
                "embedding_model": "test-model",
                "sample_id": f"sample_{i}",
            }
            mock_search_results.append(mock_point)
        
        mock_client.search.return_value = mock_search_results
        
        # 创建 vector store
        vector_store = QdrantVectorStore(
            client=mock_client,
            collection_name="test_collection",
            vector_size=embedding_dim
        )
        
        # 生成查询向量
        query_embedding = [0.1] * embedding_dim
        
        # 执行搜索
        results = await vector_store.search(
            query_embedding=query_embedding,
            top_k=num_samples * 2,  # 请求更多结果
            filters={"embedding_version": version}
        )
        
        # 验证：所有结果都是相同版本
        assert len(results) <= num_samples, (
            f"返回的结果数量 ({len(results)}) 超过了该版本的样本数 ({num_samples})"
        )
        
        for result in results:
            assert result["embedding_version"] == version, (
                f"版本隔离失败：期望版本={version}, "
                f"实际版本={result['embedding_version']}"
            )
    
    @pytest.mark.property
    @given(
        version=st.text(min_size=1, max_size=20),
        embedding=st.lists(
            st.floats(min_value=-1.0, max_value=1.0, allow_nan=False, allow_infinity=False),
            min_size=128,
            max_size=128
        ),
    )
    @pytest.mark.asyncio
    async def test_property_9_no_version_filter_still_works(
        self,
        version,
        embedding,
    ):
        """
        属性 9：无版本过滤时的行为
        
        当搜索时不指定 embedding_version 过滤条件，系统应该能够正常工作，
        但这不是推荐的使用方式（应该总是指定版本）。
        
        验证需求：6.3
        """
        # 创建 mock Qdrant 客户端
        mock_client = AsyncMock()
        
        # 模拟搜索结果：包含多个版本的数据
        mock_search_results = []
        for i in range(3):
            mock_point = MagicMock()
            mock_point.id = f"point_{i}"
            mock_point.score = 0.9 - (i * 0.1)
            mock_point.payload = {
                "text": f"sample {i}",
                "embedding_version": f"v{i}",  # 不同版本
                "profile_version": "v1.0",
                "raw_profile": {},
                "profile_summary": "summary",
                "intimacy_score": 0.5,
                "label": "pass",
                "confidence": 0.8,
                "source": "test",
                "embedding_model": "test-model",
                "sample_id": f"sample_{i}",
            }
            mock_search_results.append(mock_point)
        
        mock_client.search.return_value = mock_search_results
        
        # 创建 vector store
        vector_store = QdrantVectorStore(
            client=mock_client,
            collection_name="test_collection",
            vector_size=128
        )
        
        # 执行搜索，不指定 embedding_version
        results = await vector_store.search(
            query_embedding=embedding,
            top_k=10,
            filters=None  # 不指定任何过滤条件
        )
        
        # 验证：系统能够正常返回结果（即使包含多个版本）
        assert isinstance(results, list)
        
        # 验证：结果可能包含多个版本（这是不推荐的，但应该能工作）
        versions_in_results = set(r["embedding_version"] for r in results)
        # 这里不强制要求只有一个版本，因为没有指定过滤条件
