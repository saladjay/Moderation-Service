"""Unit tests for QdrantVectorStore"""

import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest

from moderation_service.infrastructure.vector_store import QdrantVectorStore


@pytest.fixture
def mock_qdrant_client() -> AsyncMock:
    """Create a mock Qdrant client"""
    client = AsyncMock()
    client.get_collections = AsyncMock(return_value=MagicMock(collections=[]))
    client.create_collection = AsyncMock()
    client.search = AsyncMock(return_value=[])
    client.upsert = AsyncMock()
    return client


@pytest.fixture
def vector_store(mock_qdrant_client: AsyncMock) -> QdrantVectorStore:
    """Create a QdrantVectorStore instance with mock client"""
    return QdrantVectorStore(
        client=mock_qdrant_client,
        collection_name="test_collection",
        vector_size=1536,
    )


class TestQdrantVectorStore:
    """Test suite for QdrantVectorStore"""

    async def test_ensure_collection_creates_if_not_exists(
        self, vector_store: QdrantVectorStore, mock_qdrant_client: AsyncMock
    ) -> None:
        """Test that ensure_collection creates collection if it doesn't exist"""
        await vector_store.ensure_collection()

        mock_qdrant_client.get_collections.assert_called_once()
        mock_qdrant_client.create_collection.assert_called_once()

    async def test_ensure_collection_skips_if_exists(
        self, vector_store: QdrantVectorStore, mock_qdrant_client: AsyncMock
    ) -> None:
        """Test that ensure_collection skips creation if collection exists"""
        # Mock collection already exists
        mock_collection = MagicMock()
        mock_collection.name = "test_collection"
        mock_qdrant_client.get_collections = AsyncMock(
            return_value=MagicMock(collections=[mock_collection])
        )

        await vector_store.ensure_collection()

        mock_qdrant_client.get_collections.assert_called_once()
        mock_qdrant_client.create_collection.assert_not_called()

    async def test_insert_generates_uuid_and_calls_upsert(
        self, vector_store: QdrantVectorStore, mock_qdrant_client: AsyncMock
    ) -> None:
        """Test that insert generates a UUID and calls upsert"""
        embedding = [0.1] * 1536
        metadata = {
            "text": "test text",
            "profile_version": "v1.0",
            "raw_profile": {"age": 25, "gender": "female", "intimacy_stage": 3},
            "profile_summary": "test summary",
            "intimacy_score": 0.5,
            "label": "pass",
            "confidence": 0.9,
            "embedding_model": "text-embedding-3-large",
            "embedding_version": "v2025_01",
            "source": "third_party",
            "sample_id": "sample-123",
        }

        point_id = await vector_store.insert(embedding, metadata)

        # Verify UUID format
        assert isinstance(point_id, str)
        uuid.UUID(point_id)  # Should not raise

        # Verify upsert was called
        mock_qdrant_client.upsert.assert_called_once()
        call_args = mock_qdrant_client.upsert.call_args
        assert call_args.kwargs["collection_name"] == "test_collection"
        assert len(call_args.kwargs["points"]) == 1

    async def test_search_returns_empty_list_when_no_results(
        self, vector_store: QdrantVectorStore, mock_qdrant_client: AsyncMock
    ) -> None:
        """Test that search returns empty list when no results"""
        query_embedding = [0.1] * 1536

        results = await vector_store.search(query_embedding, top_k=10)

        assert results == []
        mock_qdrant_client.search.assert_called_once()

    async def test_search_with_filters_builds_correct_filter(
        self, vector_store: QdrantVectorStore, mock_qdrant_client: AsyncMock
    ) -> None:
        """Test that search with filters builds correct Qdrant filter"""
        query_embedding = [0.1] * 1536
        filters = {
            "embedding_version": "v2025_01",
            "profile_version": "v1.0",
            "intimacy_stage": 3,
            "gender": "female",
            "age": 25,
        }

        await vector_store.search(query_embedding, top_k=10, filters=filters)

        mock_qdrant_client.search.assert_called_once()
        call_args = mock_qdrant_client.search.call_args
        assert call_args.kwargs["query_filter"] is not None

    async def test_search_formats_results_correctly(
        self, vector_store: QdrantVectorStore, mock_qdrant_client: AsyncMock
    ) -> None:
        """Test that search formats results correctly"""
        query_embedding = [0.1] * 1536

        # Mock search result
        mock_point = MagicMock()
        mock_point.id = "test-id-123"
        mock_point.score = 0.95
        mock_point.payload = {
            "text": "test text",
            "profile_version": "v1.0",
            "raw_profile": {"age": 25},
            "profile_summary": "test summary",
            "intimacy_score": 0.5,
            "label": "pass",
            "confidence": 0.9,
            "embedding_version": "v2025_01",
            "embedding_model": "text-embedding-3-large",
            "source": "retrieval",
            "sample_id": "sample-123",
        }
        mock_qdrant_client.search = AsyncMock(return_value=[mock_point])

        results = await vector_store.search(query_embedding, top_k=10)

        assert len(results) == 1
        result = results[0]
        assert result["id"] == "test-id-123"
        assert result["similarity"] == 0.95
        assert result["text"] == "test text"
        assert result["profile_version"] == "v1.0"
        assert result["result"]["score"] == 0.5
        assert result["result"]["label"] == "pass"

    async def test_secondary_filter_removes_mismatched_intimacy_stage(
        self, vector_store: QdrantVectorStore, mock_qdrant_client: AsyncMock
    ) -> None:
        """Test that secondary filter removes results with mismatched intimacy_stage"""
        query_embedding = [0.1] * 1536
        filters = {"intimacy_stage": 3}

        # Mock search result with intimacy_stage = 5 (too far from 3)
        mock_point = MagicMock()
        mock_point.id = "test-id-123"
        mock_point.score = 0.95
        mock_point.payload = {
            "text": "test text",
            "intimacy_stage": 5,  # More than ±1 from filter
            "profile_version": "v1.0",
            "raw_profile": {},
            "profile_summary": "test summary",
            "intimacy_score": 0.5,
            "label": "pass",
            "confidence": 0.9,
            "embedding_version": "v2025_01",
            "embedding_model": "text-embedding-3-large",
            "source": "retrieval",
            "sample_id": "sample-123",
        }
        mock_qdrant_client.search = AsyncMock(return_value=[mock_point])

        results = await vector_store.search(query_embedding, top_k=10, filters=filters)

        # Should be filtered out by secondary filter
        assert len(results) == 0

    async def test_secondary_filter_keeps_matched_intimacy_stage(
        self, vector_store: QdrantVectorStore, mock_qdrant_client: AsyncMock
    ) -> None:
        """Test that secondary filter keeps results with matched intimacy_stage"""
        query_embedding = [0.1] * 1536
        filters = {"intimacy_stage": 3}

        # Mock search result with intimacy_stage = 4 (within ±1 of 3)
        mock_point = MagicMock()
        mock_point.id = "test-id-123"
        mock_point.score = 0.95
        mock_point.payload = {
            "text": "test text",
            "intimacy_stage": 4,  # Within ±1 of filter
            "profile_version": "v1.0",
            "raw_profile": {},
            "profile_summary": "test summary",
            "intimacy_score": 0.5,
            "label": "pass",
            "confidence": 0.9,
            "embedding_version": "v2025_01",
            "embedding_model": "text-embedding-3-large",
            "source": "retrieval",
            "sample_id": "sample-123",
        }
        mock_qdrant_client.search = AsyncMock(return_value=[mock_point])

        results = await vector_store.search(query_embedding, top_k=10, filters=filters)

        # Should pass secondary filter
        assert len(results) == 1
