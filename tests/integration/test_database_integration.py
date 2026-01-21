"""数据库集成测试

测试数据完整性和并发写入场景
需求：3.2, 10.1

注意：
- 这些测试默认使用 SQLite 内存数据库进行快速测试
- 设置环境变量 TEST_DATABASE_URL 可以使用真实的 PostgreSQL 进行完整集成测试
- 例如: TEST_DATABASE_URL=postgresql://postgres:postgres@localhost:5432/moderation_test
"""

import asyncio
import os
import uuid
from concurrent.futures import ThreadPoolExecutor
from typing import List

import pytest

from moderation_service.infrastructure.database import (
    DatabaseManager,
    SampleRepository,
)


# 使用环境变量或默认使用 SQLite 内存数据库
TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL", "sqlite:///:memory:")
USE_POSTGRESQL = TEST_DATABASE_URL.startswith("postgresql")


@pytest.fixture(scope="function")
def db_manager():
    """创建测试数据库管理器

    默认使用 SQLite 内存数据库，可通过环境变量切换到 PostgreSQL
    """
    manager = DatabaseManager(TEST_DATABASE_URL, async_mode=False)
    manager.create_tables_sync()
    yield manager
    # 清理：删除所有测试数据
    manager.drop_tables_sync()


@pytest.fixture(scope="function")
def async_db_manager():
    """创建异步测试数据库管理器

    注意：SQLite 不支持真正的异步操作，此 fixture 仅用于 PostgreSQL
    """
    if not USE_POSTGRESQL:
        pytest.skip("Async tests require PostgreSQL")

    manager = DatabaseManager(TEST_DATABASE_URL, async_mode=True)
    # 使用同步方式创建表（因为 fixture 不是 async）
    import asyncio

    asyncio.run(manager.create_tables())
    yield manager
    asyncio.run(manager.drop_tables())


@pytest.fixture
def sample_repository(db_manager):
    """创建样本仓库（同步）"""
    return SampleRepository(db_manager)


@pytest.fixture
def async_sample_repository(async_db_manager):
    """创建样本仓库（异步）"""
    return SampleRepository(async_db_manager)


class TestDataIntegrity:
    """测试数据完整性（需求 3.2）"""

    def test_complete_sample_storage_and_retrieval(self, sample_repository):
        """测试完整样本的存储和检索

        验证所有字段都能正确存储和检索，包括：
        - 输入字段（text, profile_version, raw_profile, profile_summary）
        - 输出字段（intimacy_score, label, confidence）
        - 元数据字段（embedding_model, embedding_version, model_provider, model_version, source）
        - 时间戳字段（created_at）
        """
        # 准备完整的测试数据
        test_data = {
            "text": "你好，很高兴认识你。我觉得我们很聊得来。",
            "profile_version": "v2.0",
            "raw_profile": {
                "age": 28,
                "gender": "female",
                "persona": "温柔体贴",
                "intimacy_stage": 3,
                "chat_style": "轻松幽默",
                "attachment": "安全型",
            },
            "profile_summary": "年龄:28\n性别:female\n人设:温柔体贴\n亲密阶段:3\n沟通风格:轻松幽默\n依恋类型:安全型",
            "intimacy_score": 0.72,
            "label": "pass",
            "confidence": 0.95,
            "embedding_model": "text-embedding-3-large",
            "embedding_version": "v2025_01",
            "model_provider": "openai",
            "model_version": "gpt-4-turbo",
            "source": "third_party",
        }

        # 插入样本
        sample_id = sample_repository.insert_sample_sync(**test_data)

        # 验证返回有效的 UUID
        assert uuid.UUID(sample_id)

        # 检索样本
        retrieved = sample_repository.get_sample_by_id_sync(sample_id)

        # 验证所有字段
        assert retrieved is not None
        assert retrieved["id"] == sample_id
        assert retrieved["text"] == test_data["text"]
        assert retrieved["profile_version"] == test_data["profile_version"]
        assert retrieved["raw_profile"] == test_data["raw_profile"]
        assert retrieved["profile_summary"] == test_data["profile_summary"]
        assert retrieved["intimacy_score"] == test_data["intimacy_score"]
        assert retrieved["label"] == test_data["label"]
        assert retrieved["confidence"] == test_data["confidence"]
        assert retrieved["embedding_model"] == test_data["embedding_model"]
        assert retrieved["embedding_version"] == test_data["embedding_version"]
        assert retrieved["model_provider"] == test_data["model_provider"]
        assert retrieved["model_version"] == test_data["model_version"]
        assert retrieved["source"] == test_data["source"]
        assert retrieved["created_at"] is not None

    def test_json_field_integrity(self, sample_repository):
        """测试 JSON 字段（raw_profile）的完整性

        验证复杂的 JSON 数据能够正确存储和检索，包括：
        - 嵌套对象
        - 数组
        - 特殊字符
        """
        complex_profile = {
            "age": 25,
            "gender": "female",
            "persona": "温柔体贴",
            "intimacy_stage": 2,
            "interests": ["阅读", "旅行", "音乐"],
            "preferences": {
                "communication_style": "直接",
                "topics": ["科技", "艺术"],
            },
            "special_chars": "测试特殊字符: @#$%^&*()",
        }

        sample_id = sample_repository.insert_sample_sync(
            text="测试 JSON 完整性",
            profile_version="v2.0",
            raw_profile=complex_profile,
            profile_summary="测试摘要",
            intimacy_score=0.5,
            label="pass",
            embedding_model="test-model",
            embedding_version="v1",
            source="rule",
        )

        # 检索并验证
        retrieved = sample_repository.get_sample_by_id_sync(sample_id)
        assert retrieved["raw_profile"] == complex_profile
        assert retrieved["raw_profile"]["interests"] == ["阅读", "旅行", "音乐"]
        assert retrieved["raw_profile"]["preferences"]["communication_style"] == "直接"
        assert retrieved["raw_profile"]["special_chars"] == "测试特殊字符: @#$%^&*()"

    def test_optional_fields_handling(self, sample_repository):
        """测试可选字段的处理

        验证可选字段（confidence, model_provider, model_version）
        可以为 None 且正确存储
        """
        sample_id = sample_repository.insert_sample_sync(
            text="测试可选字段",
            profile_version="v1.0",
            raw_profile={"age": 30},
            profile_summary="年龄:30",
            intimacy_score=0.6,
            label="warn",
            embedding_model="test-model",
            embedding_version="v1",
            source="rule",
            # 不提供可选字段
        )

        retrieved = sample_repository.get_sample_by_id_sync(sample_id)
        assert retrieved["confidence"] is None
        assert retrieved["model_provider"] is None
        assert retrieved["model_version"] is None

    def test_unicode_text_handling(self, sample_repository):
        """测试 Unicode 文本的处理

        验证各种语言和特殊字符能够正确存储
        """
        unicode_texts = [
            "你好世界 🌍",
            "Hello مرحبا שלום",
            "Emoji test: 😀😃😄😁",
            "Special: \n\t\r",
        ]

        for text in unicode_texts:
            sample_id = sample_repository.insert_sample_sync(
                text=text,
                profile_version="v1.0",
                raw_profile={},
                profile_summary="",
                intimacy_score=0.5,
                label="pass",
                embedding_model="test",
                embedding_version="v1",
                source="rule",
            )

            retrieved = sample_repository.get_sample_by_id_sync(sample_id)
            assert retrieved["text"] == text

    def test_query_filters_accuracy(self, sample_repository):
        """测试查询过滤器的准确性

        验证各种过滤条件能够正确工作
        """
        # 插入不同组合的测试数据
        test_samples = [
            {
                "text": "样本1",
                "profile_version": "v2.0",
                "embedding_version": "v2025_01",
                "label": "pass",
                "source": "third_party",
            },
            {
                "text": "样本2",
                "profile_version": "v2.0",
                "embedding_version": "v2025_01",
                "label": "warn",
                "source": "rule",
            },
            {
                "text": "样本3",
                "profile_version": "v1.0",
                "embedding_version": "v2024_12",
                "label": "pass",
                "source": "third_party",
            },
            {
                "text": "样本4",
                "profile_version": "v2.0",
                "embedding_version": "v2024_12",
                "label": "reject",
                "source": "local_model",
            },
        ]

        for sample in test_samples:
            sample_repository.insert_sample_sync(
                text=sample["text"],
                profile_version=sample["profile_version"],
                raw_profile={},
                profile_summary="",
                intimacy_score=0.5,
                label=sample["label"],
                embedding_model="test",
                embedding_version=sample["embedding_version"],
                source=sample["source"],
            )

        # 测试单一过滤条件
        results = sample_repository.query_samples_sync(profile_version="v2.0")
        assert len(results) == 3

        results = sample_repository.query_samples_sync(embedding_version="v2025_01")
        assert len(results) == 2

        results = sample_repository.query_samples_sync(label="pass")
        assert len(results) == 2

        results = sample_repository.query_samples_sync(source="third_party")
        assert len(results) == 2

        # 测试组合过滤条件
        results = sample_repository.query_samples_sync(
            profile_version="v2.0", embedding_version="v2025_01"
        )
        assert len(results) == 2

        results = sample_repository.query_samples_sync(
            profile_version="v2.0", label="pass"
        )
        assert len(results) == 1
        assert results[0]["text"] == "样本1"

        # 测试计数功能
        count = sample_repository.count_samples_sync(profile_version="v2.0")
        assert count == 3

        count = sample_repository.count_samples_sync(
            profile_version="v2.0", embedding_version="v2025_01", label="pass"
        )
        assert count == 1


class TestConcurrentWrites:
    """测试并发写入（需求 10.1）

    注意：SQLite 内存数据库不支持多线程并发，这些测试需要 PostgreSQL
    """

    @pytest.mark.skipif(not USE_POSTGRESQL, reason="Concurrent tests require PostgreSQL")
    def test_concurrent_inserts_sync(self, sample_repository):
        """测试同步并发插入

        验证多个线程同时插入数据时不会发生冲突或数据丢失
        """
        num_threads = 10
        samples_per_thread = 5

        def insert_samples(thread_id: int) -> List[str]:
            """每个线程插入多个样本"""
            inserted_ids = []
            for i in range(samples_per_thread):
                sample_id = sample_repository.insert_sample_sync(
                    text=f"Thread {thread_id} - Sample {i}",
                    profile_version="v2.0",
                    raw_profile={"thread_id": thread_id, "sample_num": i},
                    profile_summary=f"线程:{thread_id} 样本:{i}",
                    intimacy_score=0.5 + (i * 0.1),
                    label="pass",
                    embedding_model="test-model",
                    embedding_version="v1",
                    source="rule",
                )
                inserted_ids.append(sample_id)
            return inserted_ids

        # 使用线程池并发执行
        with ThreadPoolExecutor(max_workers=num_threads) as executor:
            futures = [executor.submit(insert_samples, i) for i in range(num_threads)]
            results = [future.result() for future in futures]

        # 验证所有样本都被插入
        all_ids = [sample_id for thread_ids in results for sample_id in thread_ids]
        assert len(all_ids) == num_threads * samples_per_thread

        # 验证所有 ID 都是唯一的
        assert len(set(all_ids)) == len(all_ids)

        # 验证所有样本都能被检索到
        for sample_id in all_ids:
            retrieved = sample_repository.get_sample_by_id_sync(sample_id)
            assert retrieved is not None

        # 验证总数正确
        total_count = sample_repository.count_samples_sync()
        assert total_count >= num_threads * samples_per_thread

    @pytest.mark.asyncio
    async def test_concurrent_inserts_async(self, async_sample_repository):
        """测试异步并发插入

        验证多个协程同时插入数据时不会发生冲突或数据丢失
        """
        num_tasks = 10
        samples_per_task = 5

        async def insert_samples(task_id: int) -> List[str]:
            """每个任务插入多个样本"""
            inserted_ids = []
            for i in range(samples_per_task):
                sample_id = await async_sample_repository.insert_sample(
                    text=f"Task {task_id} - Sample {i}",
                    profile_version="v2.0",
                    raw_profile={"task_id": task_id, "sample_num": i},
                    profile_summary=f"任务:{task_id} 样本:{i}",
                    intimacy_score=0.5 + (i * 0.1),
                    label="pass",
                    embedding_model="test-model",
                    embedding_version="v1",
                    source="rule",
                )
                inserted_ids.append(sample_id)
            return inserted_ids

        # 并发执行所有任务
        tasks = [insert_samples(i) for i in range(num_tasks)]
        results = await asyncio.gather(*tasks)

        # 验证所有样本都被插入
        all_ids = [sample_id for task_ids in results for sample_id in task_ids]
        assert len(all_ids) == num_tasks * samples_per_task

        # 验证所有 ID 都是唯一的
        assert len(set(all_ids)) == len(all_ids)

        # 验证所有样本都能被检索到
        for sample_id in all_ids:
            retrieved = await async_sample_repository.get_sample_by_id(sample_id)
            assert retrieved is not None

        # 验证总数正确
        total_count = await async_sample_repository.count_samples()
        assert total_count >= num_tasks * samples_per_task

    @pytest.mark.skipif(not USE_POSTGRESQL, reason="Concurrent tests require PostgreSQL")
    def test_concurrent_reads_and_writes(self, sample_repository):
        """测试并发读写

        验证在写入的同时进行读取不会导致数据不一致
        """
        # 先插入一些初始数据
        initial_ids = []
        for i in range(5):
            sample_id = sample_repository.insert_sample_sync(
                text=f"Initial sample {i}",
                profile_version="v2.0",
                raw_profile={"index": i},
                profile_summary=f"初始样本 {i}",
                intimacy_score=0.5,
                label="pass",
                embedding_model="test",
                embedding_version="v1",
                source="rule",
            )
            initial_ids.append(sample_id)

        def write_task(thread_id: int) -> int:
            """写入任务"""
            for i in range(3):
                sample_repository.insert_sample_sync(
                    text=f"Write thread {thread_id} - {i}",
                    profile_version="v2.0",
                    raw_profile={},
                    profile_summary="",
                    intimacy_score=0.5,
                    label="pass",
                    embedding_model="test",
                    embedding_version="v1",
                    source="rule",
                )
            return thread_id

        def read_task(thread_id: int) -> int:
            """读取任务"""
            for sample_id in initial_ids:
                retrieved = sample_repository.get_sample_by_id_sync(sample_id)
                assert retrieved is not None
                assert retrieved["id"] == sample_id
            return thread_id

        # 混合执行读写任务
        with ThreadPoolExecutor(max_workers=10) as executor:
            write_futures = [executor.submit(write_task, i) for i in range(3)]
            read_futures = [executor.submit(read_task, i) for i in range(7)]

            # 等待所有任务完成
            for future in write_futures + read_futures:
                future.result()

        # 验证初始数据仍然完整
        for sample_id in initial_ids:
            retrieved = sample_repository.get_sample_by_id_sync(sample_id)
            assert retrieved is not None

    @pytest.mark.skipif(not USE_POSTGRESQL, reason="Concurrent tests require PostgreSQL")
    def test_transaction_isolation(self, sample_repository):
        """测试事务隔离

        验证一个事务的写入不会影响其他事务的读取
        """

        def insert_and_verify(thread_id: int) -> bool:
            """插入样本并立即验证"""
            sample_id = sample_repository.insert_sample_sync(
                text=f"Transaction test {thread_id}",
                profile_version="v2.0",
                raw_profile={"thread_id": thread_id},
                profile_summary=f"事务测试 {thread_id}",
                intimacy_score=0.5,
                label="pass",
                embedding_model="test",
                embedding_version="v1",
                source="rule",
            )

            # 立即读取刚插入的数据
            retrieved = sample_repository.get_sample_by_id_sync(sample_id)
            return retrieved is not None and retrieved["id"] == sample_id

        # 并发执行多个事务
        with ThreadPoolExecutor(max_workers=5) as executor:
            futures = [executor.submit(insert_and_verify, i) for i in range(5)]
            results = [future.result() for future in futures]

        # 验证所有事务都成功
        assert all(results)


class TestEdgeCases:
    """测试边界情况"""

    def test_empty_profile_handling(self, sample_repository):
        """测试空用户画像的处理"""
        sample_id = sample_repository.insert_sample_sync(
            text="测试空画像",
            profile_version="v1.0",
            raw_profile={},  # 空画像
            profile_summary="",  # 空摘要
            intimacy_score=0.5,
            label="pass",
            embedding_model="test",
            embedding_version="v1",
            source="rule",
        )

        retrieved = sample_repository.get_sample_by_id_sync(sample_id)
        assert retrieved is not None
        assert retrieved["raw_profile"] == {}
        assert retrieved["profile_summary"] == ""

    def test_very_long_text(self, sample_repository):
        """测试非常长的文本"""
        long_text = "测试文本 " * 1000  # 约 5000 字符

        sample_id = sample_repository.insert_sample_sync(
            text=long_text,
            profile_version="v1.0",
            raw_profile={},
            profile_summary="",
            intimacy_score=0.5,
            label="pass",
            embedding_model="test",
            embedding_version="v1",
            source="rule",
        )

        retrieved = sample_repository.get_sample_by_id_sync(sample_id)
        assert retrieved is not None
        assert retrieved["text"] == long_text

    def test_boundary_scores(self, sample_repository):
        """测试边界评分值"""
        boundary_scores = [0.0, 0.5, 1.0]

        for score in boundary_scores:
            sample_id = sample_repository.insert_sample_sync(
                text=f"测试评分 {score}",
                profile_version="v1.0",
                raw_profile={},
                profile_summary="",
                intimacy_score=score,
                label="pass",
                embedding_model="test",
                embedding_version="v1",
                source="rule",
            )

            retrieved = sample_repository.get_sample_by_id_sync(sample_id)
            assert retrieved["intimacy_score"] == score


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
