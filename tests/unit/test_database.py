"""数据库模块单元测试"""

import uuid
from datetime import datetime

import pytest

from moderation_service.infrastructure.database import (
    DatabaseManager,
    IntimacySample,
    SampleRepository,
)


@pytest.fixture
def db_manager():
    """创建测试数据库管理器（使用内存 SQLite）"""
    # 使用 SQLite 内存数据库进行测试
    manager = DatabaseManager("sqlite:///:memory:", async_mode=False)
    manager.create_tables_sync()
    yield manager
    manager.drop_tables_sync()


@pytest.fixture
def sample_repository(db_manager):
    """创建样本仓库"""
    return SampleRepository(db_manager)


def test_create_tables(db_manager):
    """测试创建表"""
    # 表已经在 fixture 中创建，验证可以获取会话
    session = db_manager.get_session()
    assert session is not None
    session.close()


def test_insert_sample_sync(sample_repository):
    """测试插入样本（同步）"""
    sample_id = sample_repository.insert_sample_sync(
        text="你好，很高兴认识你",
        profile_version="v2.0",
        raw_profile={"age": 25, "gender": "female", "intimacy_stage": 2},
        profile_summary="年龄:25\n性别:female\n亲密阶段:2",
        intimacy_score=0.65,
        label="pass",
        embedding_model="text-embedding-3-large",
        embedding_version="v2025_01",
        source="third_party",
        confidence=0.95,
        model_provider="openai",
        model_version="gpt-4",
    )

    # 验证返回的是有效的 UUID
    assert uuid.UUID(sample_id)


def test_get_sample_by_id_sync(sample_repository):
    """测试根据 ID 查询样本（同步）"""
    # 先插入一个样本
    sample_id = sample_repository.insert_sample_sync(
        text="测试文本",
        profile_version="v2.0",
        raw_profile={"age": 30},
        profile_summary="年龄:30",
        intimacy_score=0.5,
        label="warn",
        embedding_model="test-model",
        embedding_version="v1",
        source="rule",
    )

    # 查询样本
    sample = sample_repository.get_sample_by_id_sync(sample_id)

    assert sample is not None
    assert sample["id"] == sample_id
    assert sample["text"] == "测试文本"
    assert sample["intimacy_score"] == 0.5
    assert sample["label"] == "warn"
    assert sample["source"] == "rule"


def test_get_sample_by_id_not_found(sample_repository):
    """测试查询不存在的样本"""
    random_id = str(uuid.uuid4())
    sample = sample_repository.get_sample_by_id_sync(random_id)
    assert sample is None


def test_query_samples_sync(sample_repository):
    """测试查询样本列表（同步）"""
    # 插入多个样本
    for i in range(5):
        sample_repository.insert_sample_sync(
            text=f"文本 {i}",
            profile_version="v2.0",
            raw_profile={"age": 20 + i},
            profile_summary=f"年龄:{20 + i}",
            intimacy_score=0.5 + i * 0.1,
            label="pass" if i % 2 == 0 else "warn",
            embedding_model="test-model",
            embedding_version="v2025_01",
            source="third_party" if i % 2 == 0 else "rule",
        )

    # 查询所有样本
    samples = sample_repository.query_samples_sync(limit=10)
    assert len(samples) == 5

    # 按 embedding_version 过滤
    samples = sample_repository.query_samples_sync(embedding_version="v2025_01")
    assert len(samples) == 5

    # 按 label 过滤
    samples = sample_repository.query_samples_sync(label="pass")
    assert len(samples) == 3

    # 按 source 过滤
    samples = sample_repository.query_samples_sync(source="rule")
    assert len(samples) == 2


def test_query_samples_with_pagination(sample_repository):
    """测试分页查询"""
    # 插入 10 个样本
    for i in range(10):
        sample_repository.insert_sample_sync(
            text=f"文本 {i}",
            profile_version="v2.0",
            raw_profile={"age": 20},
            profile_summary="年龄:20",
            intimacy_score=0.5,
            label="pass",
            embedding_model="test-model",
            embedding_version="v1",
            source="rule",
        )

    # 第一页
    page1 = sample_repository.query_samples_sync(limit=3, offset=0)
    assert len(page1) == 3

    # 第二页
    page2 = sample_repository.query_samples_sync(limit=3, offset=3)
    assert len(page2) == 3

    # 验证不重复
    page1_ids = {s["id"] for s in page1}
    page2_ids = {s["id"] for s in page2}
    assert len(page1_ids & page2_ids) == 0


def test_count_samples_sync(sample_repository):
    """测试统计样本数量（同步）"""
    # 插入样本
    for i in range(7):
        sample_repository.insert_sample_sync(
            text=f"文本 {i}",
            profile_version="v2.0" if i < 4 else "v1.0",
            raw_profile={"age": 20},
            profile_summary="年龄:20",
            intimacy_score=0.5,
            label="pass" if i % 2 == 0 else "reject",
            embedding_model="test-model",
            embedding_version="v2025_01",
            source="third_party",
        )

    # 统计所有样本
    total = sample_repository.count_samples_sync()
    assert total == 7

    # 按 profile_version 统计
    count = sample_repository.count_samples_sync(profile_version="v2.0")
    assert count == 4

    # 按 label 统计
    count = sample_repository.count_samples_sync(label="pass")
    assert count == 4

    # 多条件统计
    count = sample_repository.count_samples_sync(profile_version="v2.0", label="pass")
    assert count == 2


def test_sample_to_dict(db_manager):
    """测试样本转字典"""
    sample = IntimacySample(
        text="测试",
        profile_version="v2.0",
        raw_profile={"age": 25},
        profile_summary="年龄:25",
        intimacy_score=0.7,
        label="pass",
        embedding_model="test-model",
        embedding_version="v1",
        source="rule",
    )

    sample_dict = sample.to_dict()

    assert sample_dict["text"] == "测试"
    assert sample_dict["intimacy_score"] == 0.7
    assert sample_dict["label"] == "pass"
    assert sample_dict["raw_profile"] == {"age": 25}


def test_insert_sample_with_all_fields(sample_repository):
    """测试插入包含所有字段的样本"""
    sample_id = sample_repository.insert_sample_sync(
        text="完整测试",
        profile_version="v2.0",
        raw_profile={
            "age": 28,
            "gender": "male",
            "persona": "幽默",
            "intimacy_stage": 3,
            "chat_style": "轻松",
            "attachment": "安全型",
        },
        profile_summary="年龄:28\n性别:male\n人设:幽默\n亲密阶段:3\n沟通风格:轻松\n依恋类型:安全型",
        intimacy_score=0.82,
        label="pass",
        embedding_model="text-embedding-3-large",
        embedding_version="v2025_01",
        source="third_party",
        confidence=0.98,
        model_provider="openai",
        model_version="gpt-4-turbo",
    )

    # 查询并验证
    sample = sample_repository.get_sample_by_id_sync(sample_id)

    assert sample is not None
    assert sample["confidence"] == 0.98
    assert sample["model_provider"] == "openai"
    assert sample["model_version"] == "gpt-4-turbo"
    assert sample["raw_profile"]["chat_style"] == "轻松"
    assert sample["raw_profile"]["attachment"] == "安全型"


def test_query_samples_ordering(sample_repository):
    """测试查询结果按时间倒序排列"""
    # 插入 3 个样本
    ids = []
    for i in range(3):
        sample_id = sample_repository.insert_sample_sync(
            text=f"文本 {i}",
            profile_version="v2.0",
            raw_profile={"age": 20},
            profile_summary="年龄:20",
            intimacy_score=0.5,
            label="pass",
            embedding_model="test-model",
            embedding_version="v1",
            source="rule",
        )
        ids.append(sample_id)

    # 查询样本
    samples = sample_repository.query_samples_sync()

    # 验证顺序（最新的在前）
    assert samples[0]["id"] == ids[2]
    assert samples[1]["id"] == ids[1]
    assert samples[2]["id"] == ids[0]


def test_multiple_filters_combination(sample_repository):
    """测试多个过滤条件组合"""
    # 插入不同组合的样本
    sample_repository.insert_sample_sync(
        text="样本1",
        profile_version="v2.0",
        raw_profile={},
        profile_summary="",
        intimacy_score=0.5,
        label="pass",
        embedding_model="model-a",
        embedding_version="v1",
        source="rule",
    )

    sample_repository.insert_sample_sync(
        text="样本2",
        profile_version="v2.0",
        raw_profile={},
        profile_summary="",
        intimacy_score=0.6,
        label="warn",
        embedding_model="model-a",
        embedding_version="v1",
        source="third_party",
    )

    sample_repository.insert_sample_sync(
        text="样本3",
        profile_version="v1.0",
        raw_profile={},
        profile_summary="",
        intimacy_score=0.7,
        label="pass",
        embedding_model="model-a",
        embedding_version="v2",
        source="rule",
    )

    # 组合查询
    samples = sample_repository.query_samples_sync(
        embedding_version="v1", profile_version="v2.0", label="pass"
    )

    assert len(samples) == 1
    assert samples[0]["text"] == "样本1"
