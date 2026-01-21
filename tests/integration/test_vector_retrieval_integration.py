"""向量检索集成测试

测试向量存储的检索准确性和过滤逻辑。
这些测试验证 VectorStore 的完整集成逻辑，包括：
- 向量检索的准确性
- 元数据过滤
- 二次过滤逻辑
- 版本隔离

验证需求：3.1, 4.6
- 3.1: 在向量库中检索相似的历史样本
- 4.6: 二次过滤确保用户画像关键字段相近
"""

import pytest
from unittest.mock import AsyncMock, MagicMock
from qdrant_client.models import ScoredPoint

from moderation_service.infrastructure.vector_store import QdrantVectorStore
from moderation_service.core.profile import EmbeddingManager, ProfileSummaryBuilder


class MockEmbedFunction:
    """模拟 embedding 生成函数，生成可预测的向量"""
    
    def __init__(self, vector_size: int = 1536):
        self.vector_size = vector_size
        self._cache = {}  # 缓存相同文本的向量
    
    async def __call__(self, text: str) -> list[float]:
        """基于文本内容生成确定性向量
        
        使用简单的哈希算法确保相同文本生成相同向量，
        相似文本生成相似向量。
        """
        # 使用缓存确保相同输入返回相同向量
        if text in self._cache:
            return self._cache[text]
        
        # 提取文本特征用于生成向量
        # 使用字符频率和位置信息
        char_freq = {}
        for i, char in enumerate(text):
            if char not in char_freq:
                char_freq[char] = []
            char_freq[char].append(i)
        
        # 生成向量
        vector = []
        for i in range(self.vector_size):
            # 使用多个种子生成值，使向量更分散
            seed1 = hash(text[:min(10, len(text))]) % 1000
            seed2 = hash(text[-min(10, len(text)):]) % 1000
            seed3 = len(text) % 100
            
            # 组合多个因素
            value = (
                (seed1 + i * 7) % 100 / 100.0 +
                (seed2 + i * 13) % 100 / 100.0 +
                (seed3 + i * 3) % 100 / 100.0
            ) / 3.0 - 0.5
            
            vector.append(value)
        
        # 归一化向量（余弦相似度需要）
        magnitude = sum(v * v for v in vector) ** 0.5
        if magnitude > 0:
            vector = [v / magnitude for v in vector]
        
        self._cache[text] = vector
        return vector


class InMemoryVectorStore:
    """内存向量存储，用于集成测试
    
    模拟 Qdrant 的行为，但在内存中运行，便于测试。
    """
    
    def __init__(self):
        self.vectors = []  # 存储 (id, vector, payload) 元组
    
    def insert(self, vector_id: str, vector: list[float], payload: dict):
        """插入向量"""
        self.vectors.append((vector_id, vector, payload))
    
    def search(
        self,
        query_vector: list[float],
        top_k: int,
        filters: dict | None = None
    ) -> list[ScoredPoint]:
        """搜索相似向量"""
        results = []
        
        for vec_id, vec, payload in self.vectors:
            # 应用过滤器
            if filters:
                if not self._matches_filter(payload, filters):
                    continue
            
            # 计算余弦相似度
            similarity = self._cosine_similarity(query_vector, vec)
            
            # 创建 ScoredPoint
            point = MagicMock(spec=ScoredPoint)
            point.id = vec_id
            point.score = similarity
            point.payload = payload
            
            results.append(point)
        
        # 按相似度排序并返回 top_k
        results.sort(key=lambda x: x.score, reverse=True)
        return results[:top_k]
    
    def _matches_filter(self, payload: dict, filters: dict) -> bool:
        """检查 payload 是否匹配过滤器"""
        for key, value in filters.items():
            if key == "intimacy_stage":
                # 范围过滤 ±1
                payload_value = payload.get(key)
                if payload_value is None:
                    return False
                if abs(payload_value - value) > 1:
                    return False
            elif key == "age":
                # 范围过滤 ±5
                payload_value = payload.get(key)
                if payload_value is None:
                    return False
                if abs(payload_value - value) > 5:
                    return False
            else:
                # 精确匹配
                if payload.get(key) != value:
                    return False
        return True
    
    def _cosine_similarity(self, vec1: list[float], vec2: list[float]) -> float:
        """计算余弦相似度"""
        dot_product = sum(a * b for a, b in zip(vec1, vec2))
        return max(0.0, min(1.0, dot_product))  # 归一化向量的点积就是余弦相似度


@pytest.fixture
def mock_qdrant_client():
    """创建模拟的 Qdrant 客户端"""
    client = AsyncMock()
    in_memory_store = InMemoryVectorStore()
    
    # 模拟 get_collections
    client.get_collections = AsyncMock(return_value=MagicMock(collections=[]))
    
    # 模拟 create_collection
    client.create_collection = AsyncMock()
    
    # 模拟 upsert - 存储到内存
    async def mock_upsert(collection_name, points):
        for point in points:
            in_memory_store.insert(point.id, point.vector, point.payload)
    
    client.upsert = AsyncMock(side_effect=mock_upsert)
    
    # 模拟 search - 从内存检索
    async def mock_search(collection_name, query_vector, limit, query_filter=None, with_payload=True):
        # 从 query_filter 提取过滤条件
        filters = {}
        if query_filter and hasattr(query_filter, 'must'):
            for condition in query_filter.must:
                if hasattr(condition, 'key'):
                    if hasattr(condition, 'match') and condition.match is not None:
                        filters[condition.key] = condition.match.value
                    elif hasattr(condition, 'range') and condition.range is not None:
                        # 对于范围过滤，使用中间值
                        if condition.key == "intimacy_stage":
                            filters[condition.key] = (condition.range.gte + condition.range.lte) // 2
                        elif condition.key == "age":
                            filters[condition.key] = (condition.range.gte + condition.range.lte) // 2
        
        return in_memory_store.search(query_vector, limit, filters)
    
    client.search = AsyncMock(side_effect=mock_search)
    
    return client


@pytest.fixture
async def vector_store(mock_qdrant_client):
    """创建测试用的向量存储"""
    store = QdrantVectorStore(
        client=mock_qdrant_client,
        collection_name="test_retrieval_collection",
        vector_size=1536
    )
    await store.ensure_collection()
    return store


@pytest.fixture
def embedding_manager():
    """创建 embedding 管理器"""
    embed_fn = MockEmbedFunction(vector_size=1536)
    profile_builder = ProfileSummaryBuilder()
    return EmbeddingManager(
        embed_fn=embed_fn,
        active_version="v2025_01",
        profile_builder=profile_builder
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_retrieval_accuracy_with_similar_text(
    vector_store: QdrantVectorStore,
    embedding_manager: EmbeddingManager
):
    """测试检索准确性：能够检索到存储的样本
    
    验证需求 3.1: 在向量库中检索相似的历史样本
    
    注意：此测试使用模拟的 embedding 函数，主要验证检索机制本身，
    而不是语义相似度的准确性。
    """
    # 准备测试数据
    text1 = "今天天气不错，适合出去走走"
    text2 = "我很喜欢吃巧克力蛋糕"
    
    profile = {
        "age": 25,
        "gender": "female",
        "persona": "温柔体贴",
        "intimacy_stage": 3
    }
    
    # 生成 embeddings
    emb1 = await embedding_manager.generate_joint_embedding(
        text1, profile, "v1.0"
    )
    emb2 = await embedding_manager.generate_joint_embedding(
        text2, profile, "v1.0"
    )
    
    # 插入样本 1 和 2
    await vector_store.insert(
        emb1["embedding"],
        {
            "text": text1,
            "profile_version": "v1.0",
            "raw_profile": profile,
            "profile_summary": emb1["profile_summary"],
            "intimacy_score": 0.3,
            "label": "pass",
            "confidence": 0.9,
            "embedding_model": "mock-model",
            "embedding_version": "v2025_01",
            "source": "computed",
            "sample_id": "sample-1"
        }
    )
    
    await vector_store.insert(
        emb2["embedding"],
        {
            "text": text2,
            "profile_version": "v1.0",
            "raw_profile": profile,
            "profile_summary": emb2["profile_summary"],
            "intimacy_score": 0.2,
            "label": "pass",
            "confidence": 0.9,
            "embedding_model": "mock-model",
            "embedding_version": "v2025_01",
            "source": "computed",
            "sample_id": "sample-2"
        }
    )
    
    # 使用 text1 的 embedding 进行检索（应该找到自己）
    results = await vector_store.search(
        emb1["embedding"],
        top_k=2,
        filters={"embedding_version": "v2025_01"}
    )
    
    # 验证：能够检索到样本
    assert len(results) >= 1
    # 第一个结果应该是 text1 本身（相同向量）
    assert results[0]["text"] == text1
    assert results[0]["similarity"] > 0.9  # 相同向量的相似度应该接近 1
    
    # 验证返回的结果包含完整信息
    assert results[0]["result"]["score"] == 0.3
    assert results[0]["result"]["label"] == "pass"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_retrieval_with_embedding_version_isolation(
    vector_store: QdrantVectorStore,
    embedding_manager: EmbeddingManager
):
    """测试 embedding 版本隔离：只检索相同版本的向量
    
    验证需求 6.3: 禁止跨 embedding_version 混合检索
    """
    text = "测试文本"
    profile = {
        "age": 25,
        "gender": "female",
        "persona": "温柔体贴",
        "intimacy_stage": 3
    }
    
    # 生成 embedding
    emb = await embedding_manager.generate_joint_embedding(
        text, profile, "v1.0"
    )
    
    # 插入两个版本的样本
    await vector_store.insert(
        emb["embedding"],
        {
            "text": text,
            "profile_version": "v1.0",
            "raw_profile": profile,
            "profile_summary": emb["profile_summary"],
            "intimacy_score": 0.5,
            "label": "pass",
            "confidence": 0.9,
            "embedding_model": "mock-model",
            "embedding_version": "v2025_01",  # 版本 1
            "source": "computed",
            "sample_id": "sample-v1"
        }
    )
    
    await vector_store.insert(
        emb["embedding"],
        {
            "text": text,
            "profile_version": "v1.0",
            "raw_profile": profile,
            "profile_summary": emb["profile_summary"],
            "intimacy_score": 0.5,
            "label": "pass",
            "confidence": 0.9,
            "embedding_model": "mock-model",
            "embedding_version": "v2025_02",  # 版本 2
            "source": "computed",
            "sample_id": "sample-v2"
        }
    )
    
    # 只检索版本 1
    results_v1 = await vector_store.search(
        emb["embedding"],
        top_k=10,
        filters={"embedding_version": "v2025_01"}
    )
    
    # 验证：只返回版本 1 的样本
    assert len(results_v1) == 1
    assert results_v1[0]["embedding_version"] == "v2025_01"
    assert results_v1[0]["metadata"]["sample_id"] == "sample-v1"
    
    # 只检索版本 2
    results_v2 = await vector_store.search(
        emb["embedding"],
        top_k=10,
        filters={"embedding_version": "v2025_02"}
    )
    
    # 验证：只返回版本 2 的样本
    assert len(results_v2) == 1
    assert results_v2[0]["embedding_version"] == "v2025_02"
    assert results_v2[0]["metadata"]["sample_id"] == "sample-v2"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_secondary_filter_intimacy_stage(
    vector_store: QdrantVectorStore,
    embedding_manager: EmbeddingManager
):
    """测试二次过滤：亲密阶段必须在 ±1 范围内
    
    验证需求 4.6: 二次过滤确保用户画像关键字段相近
    """
    text = "测试文本"
    
    # 插入不同亲密阶段的样本
    for stage in [1, 2, 3, 4, 5]:
        profile = {
            "age": 25,
            "gender": "female",
            "persona": "温柔体贴",
            "intimacy_stage": stage
        }
        
        emb = await embedding_manager.generate_joint_embedding(
            text, profile, "v1.0"
        )
        
        await vector_store.insert(
            emb["embedding"],
            {
                "text": text,
                "profile_version": "v1.0",
                "raw_profile": profile,
                "profile_summary": emb["profile_summary"],
                "intimacy_score": 0.5,
                "label": "pass",
                "confidence": 0.9,
                "embedding_model": "mock-model",
                "embedding_version": "v2025_01",
                "source": "computed",
                "sample_id": f"sample-stage-{stage}"
            }
        )
    
    # 查询亲密阶段 3 的样本
    profile_query = {
        "age": 25,
        "gender": "female",
        "persona": "温柔体贴",
        "intimacy_stage": 3
    }
    
    emb_query = await embedding_manager.generate_joint_embedding(
        text, profile_query, "v1.0"
    )
    
    results = await vector_store.search(
        emb_query["embedding"],
        top_k=10,
        filters={
            "embedding_version": "v2025_01",
            "intimacy_stage": 3
        }
    )
    
    # 验证：只返回阶段 2, 3, 4 的样本（±1 范围内）
    assert len(results) == 3
    returned_stages = {
        r["raw_profile"]["intimacy_stage"] for r in results
    }
    assert returned_stages == {2, 3, 4}


@pytest.mark.integration
@pytest.mark.asyncio
async def test_secondary_filter_gender_exact_match(
    vector_store: QdrantVectorStore,
    embedding_manager: EmbeddingManager
):
    """测试二次过滤：性别必须完全匹配
    
    验证需求 4.6: 二次过滤确保用户画像关键字段相近
    """
    text = "测试文本"
    
    # 插入不同性别的样本
    for gender in ["male", "female"]:
        profile = {
            "age": 25,
            "gender": gender,
            "persona": "温柔体贴",
            "intimacy_stage": 3
        }
        
        emb = await embedding_manager.generate_joint_embedding(
            text, profile, "v1.0"
        )
        
        await vector_store.insert(
            emb["embedding"],
            {
                "text": text,
                "profile_version": "v1.0",
                "raw_profile": profile,
                "profile_summary": emb["profile_summary"],
                "intimacy_score": 0.5,
                "label": "pass",
                "confidence": 0.9,
                "embedding_model": "mock-model",
                "embedding_version": "v2025_01",
                "source": "computed",
                "sample_id": f"sample-{gender}"
            }
        )
    
    # 查询 female 样本
    profile_query = {
        "age": 25,
        "gender": "female",
        "persona": "温柔体贴",
        "intimacy_stage": 3
    }
    
    emb_query = await embedding_manager.generate_joint_embedding(
        text, profile_query, "v1.0"
    )
    
    results = await vector_store.search(
        emb_query["embedding"],
        top_k=10,
        filters={
            "embedding_version": "v2025_01",
            "gender": "female"
        }
    )
    
    # 验证：只返回 female 样本
    assert len(results) == 1
    assert results[0]["raw_profile"]["gender"] == "female"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_secondary_filter_age_range(
    vector_store: QdrantVectorStore,
    embedding_manager: EmbeddingManager
):
    """测试二次过滤：年龄必须在 ±5 范围内
    
    验证需求 4.6: 二次过滤确保用户画像关键字段相近
    """
    text = "测试文本"
    
    # 插入不同年龄的样本
    for age in [20, 25, 30, 35]:
        profile = {
            "age": age,
            "gender": "female",
            "persona": "温柔体贴",
            "intimacy_stage": 3
        }
        
        emb = await embedding_manager.generate_joint_embedding(
            text, profile, "v1.0"
        )
        
        await vector_store.insert(
            emb["embedding"],
            {
                "text": text,
                "profile_version": "v1.0",
                "raw_profile": profile,
                "profile_summary": emb["profile_summary"],
                "intimacy_score": 0.5,
                "label": "pass",
                "confidence": 0.9,
                "embedding_model": "mock-model",
                "embedding_version": "v2025_01",
                "source": "computed",
                "sample_id": f"sample-age-{age}"
            }
        )
    
    # 查询年龄 25 的样本
    profile_query = {
        "age": 25,
        "gender": "female",
        "persona": "温柔体贴",
        "intimacy_stage": 3
    }
    
    emb_query = await embedding_manager.generate_joint_embedding(
        text, profile_query, "v1.0"
    )
    
    results = await vector_store.search(
        emb_query["embedding"],
        top_k=10,
        filters={
            "embedding_version": "v2025_01",
            "age": 25
        }
    )
    
    # 验证：只返回年龄 20, 25, 30 的样本（±5 范围内）
    assert len(results) == 3
    returned_ages = {r["raw_profile"]["age"] for r in results}
    assert returned_ages == {20, 25, 30}


@pytest.mark.integration
@pytest.mark.asyncio
async def test_combined_filters(
    vector_store: QdrantVectorStore,
    embedding_manager: EmbeddingManager
):
    """测试组合过滤：多个过滤条件同时生效
    
    验证需求 4.6: 二次过滤确保用户画像关键字段相近
    """
    text = "测试文本"
    
    # 插入多个样本，只有一个完全匹配所有条件
    test_cases = [
        {"age": 25, "gender": "female", "intimacy_stage": 3, "should_match": True},
        {"age": 25, "gender": "male", "intimacy_stage": 3, "should_match": False},  # 性别不匹配
        {"age": 35, "gender": "female", "intimacy_stage": 3, "should_match": False},  # 年龄超出范围
        {"age": 25, "gender": "female", "intimacy_stage": 1, "should_match": False},  # 阶段超出范围
        {"age": 27, "gender": "female", "intimacy_stage": 4, "should_match": True},  # 都在范围内
    ]
    
    for i, case in enumerate(test_cases):
        profile = {
            "age": case["age"],
            "gender": case["gender"],
            "persona": "温柔体贴",
            "intimacy_stage": case["intimacy_stage"]
        }
        
        emb = await embedding_manager.generate_joint_embedding(
            text, profile, "v1.0"
        )
        
        await vector_store.insert(
            emb["embedding"],
            {
                "text": text,
                "profile_version": "v1.0",
                "raw_profile": profile,
                "profile_summary": emb["profile_summary"],
                "intimacy_score": 0.5,
                "label": "pass",
                "confidence": 0.9,
                "embedding_model": "mock-model",
                "embedding_version": "v2025_01",
                "source": "computed",
                "sample_id": f"sample-{i}"
            }
        )
    
    # 查询：年龄 25, 性别 female, 阶段 3
    profile_query = {
        "age": 25,
        "gender": "female",
        "persona": "温柔体贴",
        "intimacy_stage": 3
    }
    
    emb_query = await embedding_manager.generate_joint_embedding(
        text, profile_query, "v1.0"
    )
    
    results = await vector_store.search(
        emb_query["embedding"],
        top_k=10,
        filters={
            "embedding_version": "v2025_01",
            "age": 25,
            "gender": "female",
            "intimacy_stage": 3
        }
    )
    
    # 验证：只返回匹配所有条件的样本
    assert len(results) == 2  # 只有前两个 should_match=True 的样本
    
    # 验证所有返回的样本都满足条件
    for result in results:
        profile = result["raw_profile"]
        assert profile["gender"] == "female"
        assert 20 <= profile["age"] <= 30  # ±5
        assert 2 <= profile["intimacy_stage"] <= 4  # ±1


@pytest.mark.integration
@pytest.mark.asyncio
async def test_retrieval_returns_complete_metadata(
    vector_store: QdrantVectorStore,
    embedding_manager: EmbeddingManager
):
    """测试检索返回完整的元数据
    
    验证需求 3.2: 存储和检索历史审核样本的完整信息
    """
    text = "测试文本"
    profile = {
        "age": 25,
        "gender": "female",
        "persona": "温柔体贴",
        "intimacy_stage": 3
    }
    
    emb = await embedding_manager.generate_joint_embedding(
        text, profile, "v1.0"
    )
    
    # 插入样本
    sample_id = "test-sample-123"
    await vector_store.insert(
        emb["embedding"],
        {
            "text": text,
            "profile_version": "v1.0",
            "raw_profile": profile,
            "profile_summary": emb["profile_summary"],
            "intimacy_score": 0.75,
            "label": "warn",
            "confidence": 0.85,
            "embedding_model": "mock-model",
            "embedding_version": "v2025_01",
            "source": "third_party",
            "sample_id": sample_id
        }
    )
    
    # 检索样本
    results = await vector_store.search(
        emb["embedding"],
        top_k=1,
        filters={"embedding_version": "v2025_01"}
    )
    
    # 验证返回的元数据完整性
    assert len(results) == 1
    result = results[0]
    
    # 验证基本字段
    assert result["text"] == text
    assert result["profile_version"] == "v1.0"
    assert result["raw_profile"] == profile
    assert result["profile_summary"] == emb["profile_summary"]
    assert result["embedding_version"] == "v2025_01"
    
    # 验证审核结果
    assert result["result"]["score"] == 0.75
    assert result["result"]["label"] == "warn"
    assert result["result"]["confidence"] == 0.85
    assert result["result"]["source"] == "third_party"
    
    # 验证元数据
    assert result["metadata"]["embedding_model"] == "mock-model"
    assert result["metadata"]["sample_id"] == sample_id
    
    # 验证相似度
    assert result["similarity"] > 0.99  # 相同向量应该非常相似


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-m", "integration"])
