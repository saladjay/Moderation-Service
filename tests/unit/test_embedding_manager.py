"""单元测试：EmbeddingManager"""

import pytest
from moderation_service.core import EmbeddingManager, ProfileSummaryBuilder


@pytest.mark.asyncio
async def test_embedding_manager_basic():
    """测试 EmbeddingManager 基本功能"""
    
    # 创建 mock embedding 函数
    async def mock_embed_fn(text: str) -> list[float]:
        """模拟 embedding 生成，返回固定长度向量"""
        # 简单模拟：根据文本长度生成向量
        return [float(len(text)) / 100.0] * 128
    
    # 初始化组件
    profile_builder = ProfileSummaryBuilder()
    embedding_manager = EmbeddingManager(
        embed_fn=mock_embed_fn,
        active_version="v2025_01",
        profile_builder=profile_builder
    )
    
    # 测试数据
    text = "你好，今天天气不错"
    raw_profile = {
        "age": 25,
        "gender": "女",
        "persona": "温柔体贴",
        "intimacy_stage": 3
    }
    profile_version = "v1.0"
    
    # 生成联合 embedding
    result = await embedding_manager.generate_joint_embedding(
        text=text,
        raw_profile=raw_profile,
        profile_version=profile_version
    )
    
    # 验证返回结果
    assert "embedding" in result
    assert "embedding_version" in result
    assert "profile_version" in result
    assert "profile_summary" in result
    
    # 验证字段值
    assert isinstance(result["embedding"], list)
    assert len(result["embedding"]) == 128
    assert result["embedding_version"] == "v2025_01"
    assert result["profile_version"] == "v1.0"
    assert "年龄:25" in result["profile_summary"]
    assert "性别:女" in result["profile_summary"]


@pytest.mark.asyncio
async def test_embedding_manager_with_v2_profile():
    """测试 EmbeddingManager 使用 v2.0 画像"""
    
    async def mock_embed_fn(text: str) -> list[float]:
        return [0.5] * 256
    
    profile_builder = ProfileSummaryBuilder()
    embedding_manager = EmbeddingManager(
        embed_fn=mock_embed_fn,
        active_version="v2025_02",
        profile_builder=profile_builder
    )
    
    text = "测试文本"
    raw_profile = {
        "age": 30,
        "gender": "男",
        "persona": "幽默风趣",
        "intimacy_stage": 5,
        "chat_style": "轻松活泼",
        "attachment": "安全型"
    }
    profile_version = "v2.0"
    
    result = await embedding_manager.generate_joint_embedding(
        text=text,
        raw_profile=raw_profile,
        profile_version=profile_version
    )
    
    # 验证 v2.0 特有字段
    assert "沟通风格:轻松活泼" in result["profile_summary"]
    assert "依恋类型:安全型" in result["profile_summary"]
    assert result["embedding_version"] == "v2025_02"


@pytest.mark.asyncio
async def test_embedding_manager_joint_input_format():
    """测试联合输入的格式正确性"""
    
    captured_input = None
    
    async def capture_embed_fn(text: str) -> list[float]:
        nonlocal captured_input
        captured_input = text
        return [0.1] * 64
    
    profile_builder = ProfileSummaryBuilder()
    embedding_manager = EmbeddingManager(
        embed_fn=capture_embed_fn,
        active_version="v2025_01",
        profile_builder=profile_builder
    )
    
    text = "你好"
    raw_profile = {
        "age": 20,
        "gender": "女",
        "persona": "活泼开朗",
        "intimacy_stage": 2
    }
    
    await embedding_manager.generate_joint_embedding(
        text=text,
        raw_profile=raw_profile,
        profile_version="v1.0"
    )
    
    # 验证联合输入格式
    assert captured_input is not None
    assert "句子: 你好" in captured_input
    assert "用户画像描述:" in captured_input
    assert "年龄:20" in captured_input


@pytest.mark.asyncio
async def test_embedding_manager_invalid_profile_version():
    """测试无效的画像版本（现在会降级而不是抛出异常）"""
    
    async def mock_embed_fn(text: str) -> list[float]:
        return [0.0] * 32
    
    profile_builder = ProfileSummaryBuilder()
    embedding_manager = EmbeddingManager(
        embed_fn=mock_embed_fn,
        active_version="v2025_01",
        profile_builder=profile_builder
    )
    
    # 使用不存在的版本，现在应该降级到可用版本而不是抛出异常
    result = await embedding_manager.generate_joint_embedding(
        text="测试",
        raw_profile={"age": 25, "gender": "女", "persona": "温柔", "intimacy_stage": 3},
        profile_version="v99.0"
    )
    
    # 应该成功生成 embedding（使用降级版本）
    assert result is not None
    assert "embedding" in result
    assert len(result["embedding"]) == 32
    assert result["embedding_version"] == "v2025_01"
    # profile_version 应该是原始请求的版本
    assert result["profile_version"] == "v99.0"
    # profile_summary 应该使用降级版本生成
    assert "年龄:25" in result["profile_summary"]
