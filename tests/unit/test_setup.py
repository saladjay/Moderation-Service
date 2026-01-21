"""测试项目基础设施搭建"""

import pytest

from moderation_service import ModerationPlugin, ModerationService


def test_package_imports() -> None:
    """测试包可以正确导入"""
    assert ModerationService is not None
    assert ModerationPlugin is not None


def test_moderation_service_instantiation() -> None:
    """测试 ModerationService 可以实例化"""
    service = ModerationService()
    assert service is not None


@pytest.mark.asyncio
async def test_moderation_service_check_basic() -> None:
    """测试 ModerationService.check 方法基本功能"""
    service = ModerationService()
    result = await service.check(
        text="测试文本", dimensions=["intimacy"], context={"profile": {"age": 25}}
    )

    # 验证返回格式
    assert "decision" in result
    assert "results" in result
    assert isinstance(result["decision"], dict)
    assert isinstance(result["results"], dict)
