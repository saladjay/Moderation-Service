"""向量数据库抽象接口与 Qdrant 实现"""

import logging
import uuid
from abc import ABC, abstractmethod
from typing import Any

from qdrant_client import AsyncQdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PointStruct,
    Range,
    VectorParams,
)

logger = logging.getLogger(__name__)


class VectorStore(ABC):
    """
    向量数据库抽象接口

    支持 Qdrant、Milvus、pgvector 等多种实现。
    """

    @abstractmethod
    async def search(
        self,
        query_embedding: list[float],
        top_k: int = 10,
        filters: dict[str, Any] | None = None
    ) -> list[dict[str, Any]]:
        """
        向量相似度搜索

        Args:
            query_embedding: 查询向量
            top_k: 返回前 k 个结果
            filters: 元数据过滤条件，例如:
                {
                    "embedding_version": "v2025_01",
                    "profile_version": "v1.0",
                    "intimacy_stage": 3
                }

        Returns:
            相似样本列表，每个样本包含以下字段:
            [
                {
                    "id": str,                    # 向量 ID
                    "similarity": float,          # 相似度分数 (0~1)
                    "text": str,                  # 原始文本
                    "profile_version": str,       # 用户画像版本
                    "raw_profile": dict,          # 原始用户画像
                    "profile_summary": str,       # 画像摘要
                    "result": dict,               # 审核结果
                    "embedding_version": str,     # Embedding 版本
                    "metadata": dict              # 其他元数据
                },
                ...
            ]
        """
        pass

    @abstractmethod
    async def insert(
        self,
        embedding: list[float],
        metadata: dict[str, Any]
    ) -> str:
        """
        插入新向量

        Args:
            embedding: 向量数据
            metadata: 元数据，应包含以下字段:
                {
                    "text": str,                  # 原始文本
                    "profile_version": str,       # 用户画像版本
                    "raw_profile": dict,          # 原始用户画像
                    "profile_summary": str,       # 画像摘要
                    "intimacy_score": float,      # 亲密度评分
                    "label": str,                 # 审核标签
                    "confidence": float,          # 置信度
                    "embedding_model": str,       # Embedding 模型名称
                    "embedding_version": str,     # Embedding 版本
                    "source": str,                # 结果来源
                    "sample_id": str              # 关联的数据库样本 ID
                }

        Returns:
            向量 ID
        """
        pass


class QdrantVectorStore(VectorStore):
    """
    Qdrant 向量数据库实现

    支持 ANN 检索、元数据过滤和二次过滤逻辑。
    """

    def __init__(
        self,
        client: AsyncQdrantClient,
        collection_name: str,
        vector_size: int = 1536,
    ):
        """
        初始化 Qdrant 向量存储

        Args:
            client: Qdrant 异步客户端
            collection_name: 集合名称
            vector_size: 向量维度，默认 1536 (text-embedding-3-large)
        """
        self.client = client
        self.collection_name = collection_name
        self.vector_size = vector_size

    async def ensure_collection(self) -> None:
        """
        确保集合存在，如果不存在则创建
        """
        collections = await self.client.get_collections()
        collection_names = [c.name for c in collections.collections]

        if self.collection_name not in collection_names:
            await self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(
                    size=self.vector_size,
                    distance=Distance.COSINE,
                ),
            )

    async def search(
        self,
        query_embedding: list[float],
        top_k: int = 10,
        filters: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """
        向量相似度搜索，支持元数据过滤和二次过滤

        实现需求 3.1, 3.2, 4.6:
        - 3.1: 在向量库中检索相似的历史样本
        - 3.2: 存储和检索历史审核样本
        - 4.6: 二次过滤确保用户画像关键字段相近
        
        降级策略：
        - Qdrant 连接失败：抛出异常，由调用方处理
        - 查询失败：抛出异常，由调用方处理
        """
        try:
            # 构建 Qdrant 过滤条件
            qdrant_filter = self._build_filter(filters) if filters else None

            # 执行向量检索
            search_result = await self.client.search(  # type: ignore[attr-defined]
                collection_name=self.collection_name,
                query_vector=query_embedding,
                limit=top_k,
                query_filter=qdrant_filter,
                with_payload=True,
            )

            # 转换结果格式
            results = []
            for scored_point in search_result:
                payload = scored_point.payload or {}

                # 二次过滤：确保画像字段匹配
                if filters and not self._secondary_filter(payload, filters):
                    continue

                result = {
                    "id": str(scored_point.id),
                    "similarity": scored_point.score,
                    "text": payload.get("text", ""),
                    "profile_version": payload.get("profile_version", ""),
                    "raw_profile": payload.get("raw_profile", {}),
                    "profile_summary": payload.get("profile_summary", ""),
                    "result": {
                        "score": payload.get("intimacy_score", 0.0),
                        "label": payload.get("label", ""),
                        "confidence": payload.get("confidence", 0.0),
                        "source": payload.get("source", ""),
                    },
                    "embedding_version": payload.get("embedding_version", ""),
                    "metadata": {
                        "embedding_model": payload.get("embedding_model", ""),
                        "sample_id": payload.get("sample_id", ""),
                    },
                }
                results.append(result)

            return results
        except Exception as e:
            # 向量库查询失败，记录错误并抛出
            logger.error(
                f"Vector store search failed: {e}",
                extra={
                    "error_type": type(e).__name__,
                    "degradation_mode": "vector_store_unavailable"
                }
            )
            raise

    async def insert(
        self,
        embedding: list[float],
        metadata: dict[str, Any],
    ) -> str:
        """
        插入新向量到 Qdrant

        实现需求 3.2, 3.7:
        - 3.2: 存储历史审核样本
        - 3.7: 将新样本及其结果存入向量库
        
        降级策略：
        - Qdrant 连接失败：抛出异常，由调用方处理
        - 插入失败：抛出异常，由调用方处理
        """
        try:
            # 生成唯一 ID
            point_id = str(uuid.uuid4())

            # 构建 payload
            payload = {
                "text": metadata.get("text", ""),
                "profile_version": metadata.get("profile_version", ""),
                "raw_profile": metadata.get("raw_profile", {}),
                "profile_summary": metadata.get("profile_summary", ""),
                "intimacy_score": metadata.get("intimacy_score", 0.0),
                "label": metadata.get("label", ""),
                "confidence": metadata.get("confidence", 0.0),
                "embedding_model": metadata.get("embedding_model", ""),
                "embedding_version": metadata.get("embedding_version", ""),
                "source": metadata.get("source", ""),
                "sample_id": metadata.get("sample_id", ""),
            }

            # 提取用户画像关键字段用于过滤
            raw_profile = metadata.get("raw_profile", {})
            if raw_profile:
                payload["intimacy_stage"] = raw_profile.get("intimacy_stage")
                payload["gender"] = raw_profile.get("gender")
                payload["age"] = raw_profile.get("age")

            # 插入向量
            await self.client.upsert(
                collection_name=self.collection_name,
                points=[
                    PointStruct(
                        id=point_id,
                        vector=embedding,
                        payload=payload,
                    )
                ],
            )

            return point_id
        except Exception as e:
            # 向量库插入失败，记录错误并抛出
            logger.error(
                f"Vector store insert failed: {e}",
                extra={
                    "error_type": type(e).__name__,
                    "degradation_mode": "vector_store_unavailable"
                }
            )
            raise

    def _build_filter(self, filters: dict[str, Any]) -> Filter | None:
        """
        构建 Qdrant 过滤条件

        支持的过滤字段:
        - embedding_version: 必须匹配（版本隔离）
        - profile_version: 可选匹配
        - intimacy_stage: 范围过滤（±1 阶段）
        - gender: 精确匹配
        - age: 范围过滤（±5 岁）
        """
        conditions: list[FieldCondition] = []

        # embedding_version 必须精确匹配（版本隔离）
        if "embedding_version" in filters:
            conditions.append(
                FieldCondition(
                    key="embedding_version",
                    match=MatchValue(value=filters["embedding_version"]),
                )
            )

        # profile_version 可选匹配
        if "profile_version" in filters:
            conditions.append(
                FieldCondition(
                    key="profile_version",
                    match=MatchValue(value=filters["profile_version"]),
                )
            )

        # intimacy_stage 范围过滤（±1 阶段）
        if "intimacy_stage" in filters:
            stage = filters["intimacy_stage"]
            if isinstance(stage, (int, float)):
                conditions.append(
                    FieldCondition(
                        key="intimacy_stage",
                        range=Range(
                            gte=max(1, stage - 1),
                            lte=stage + 1,
                        ),
                    )
                )

        # gender 精确匹配
        if "gender" in filters:
            conditions.append(
                FieldCondition(
                    key="gender",
                    match=MatchValue(value=filters["gender"]),
                )
            )

        # age 范围过滤（±5 岁）
        if "age" in filters:
            age = filters["age"]
            if isinstance(age, (int, float)):
                conditions.append(
                    FieldCondition(
                        key="age",
                        range=Range(
                            gte=max(0, age - 5),
                            lte=age + 5,
                        ),
                    )
                )

        return Filter(must=conditions) if conditions else None  # type: ignore[arg-type]

    def _secondary_filter(
        self,
        payload: dict[str, Any],
        filters: dict[str, Any]
    ) -> bool:
        """
        二次过滤逻辑，确保用户画像关键字段相近

        实现需求 4.6: 在向量检索后进行二次过滤

        过滤规则:
        - intimacy_stage: 必须在 ±1 范围内
        - gender: 必须完全匹配
        - age: 必须在 ±5 范围内
        """
        # intimacy_stage 检查
        if "intimacy_stage" in filters:
            filter_stage = filters["intimacy_stage"]
            payload_stage = payload.get("intimacy_stage")

            if (
                payload_stage is not None
                and isinstance(filter_stage, (int, float))
                and abs(payload_stage - filter_stage) > 1
            ):
                return False

        # gender 检查
        if "gender" in filters:
            filter_gender = filters["gender"]
            payload_gender = payload.get("gender")

            if payload_gender != filter_gender:
                return False

        # age 检查
        if "age" in filters:
            filter_age = filters["age"]
            payload_age = payload.get("age")

            if (
                payload_age is not None
                and isinstance(filter_age, (int, float))
                and abs(payload_age - filter_age) > 5
            ):
                return False

        return True
