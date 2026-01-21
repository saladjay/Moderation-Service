"""ModerationService 单元测试"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from moderation_service.core import ModerationService


class TestModerationServiceInit:
    """测试 ModerationService 初始化"""

    def test_init_with_defaults(self):
        """测试使用默认参数初始化"""
        service = ModerationService()

        assert service.plugin_config == {}
        assert service.default_policy == "default"
        assert service.default_dimensions is None
        assert service.pipeline_executor is not None

    def test_init_with_custom_config(self):
        """测试使用自定义配置初始化"""
        config = {
            "intimacy": {
                "threshold": 0.7,
                "retrieval_threshold": 0.95,
            }
        }

        service = ModerationService(
            plugin_config=config,
            default_policy="strict",
            default_dimensions=["intimacy"],
        )

        assert service.plugin_config == config
        assert service.default_policy == "strict"
        assert service.default_dimensions == ["intimacy"]


class TestModerationServiceCheck:
    """测试 ModerationService.check 方法"""

    @pytest.mark.asyncio
    async def test_check_basic(self):
        """测试基本审核流程"""
        service = ModerationService()

        result = await service.check(
            text="你好，很高兴认识你",
            dimensions=["intimacy"],
            context={
                "profile": {
                    "age": 25,
                    "gender": "female",
                    "persona": "温柔体贴",
                    "intimacy_stage": 1,
                },
                "profile_version": "v1.0",
            },
        )

        # 验证响应结构
        assert "decision" in result
        assert "results" in result
        assert "metadata" in result

        # 验证 decision 结构
        assert "final" in result["decision"]
        assert "by" in result["decision"]
        assert "details" in result["decision"]
        assert result["decision"]["final"] in ["pass", "warn", "rewrite", "reject"]

        # 验证 results 结构
        assert "intimacy" in result["results"]
        intimacy_result = result["results"]["intimacy"]
        assert "score" in intimacy_result
        assert "label" in intimacy_result
        assert "reason" in intimacy_result
        assert "extra" in intimacy_result

        # 验证 metadata 结构
        assert result["metadata"]["dimensions"] == ["intimacy"]
        assert result["metadata"]["policy"] == "default"
        assert "duration_ms" in result["metadata"]
        assert result["metadata"]["duration_ms"] >= 0

    @pytest.mark.asyncio
    async def test_check_with_default_dimensions(self):
        """测试使用默认维度"""
        service = ModerationService(default_dimensions=["intimacy"])

        result = await service.check(
            text="你好",
            context={
                "profile": {
                    "age": 25,
                    "gender": "female",
                    "persona": "温柔体贴",
                    "intimacy_stage": 1,
                },
                "profile_version": "v1.0",
            },
        )

        # 应该使用默认维度
        assert result["metadata"]["dimensions"] == ["intimacy"]
        assert "intimacy" in result["results"]

    @pytest.mark.asyncio
    async def test_check_with_default_policy(self):
        """测试使用默认策略"""
        service = ModerationService(default_policy="strict")

        result = await service.check(
            text="你好",
            dimensions=["intimacy"],
            context={
                "profile": {
                    "age": 25,
                    "gender": "female",
                    "persona": "温柔体贴",
                    "intimacy_stage": 1,
                },
                "profile_version": "v1.0",
            },
        )

        # 应该使用默认策略
        assert result["metadata"]["policy"] == "strict"

    @pytest.mark.asyncio
    async def test_check_with_custom_policy(self):
        """测试使用自定义策略"""
        service = ModerationService(default_policy="default")

        result = await service.check(
            text="你好",
            dimensions=["intimacy"],
            context={
                "profile": {
                    "age": 25,
                    "gender": "female",
                    "persona": "温柔体贴",
                    "intimacy_stage": 1,
                },
                "profile_version": "v1.0",
            },
            policy="custom",
        )

        # 应该使用指定的策略
        assert result["metadata"]["policy"] == "custom"

    @pytest.mark.asyncio
    async def test_check_with_empty_context(self):
        """测试空上下文"""
        service = ModerationService()

        result = await service.check(
            text="你好",
            dimensions=["intimacy"],
        )

        # 应该能正常处理空上下文
        assert "decision" in result
        assert "results" in result

    @pytest.mark.asyncio
    async def test_check_with_unknown_dimension(self):
        """测试未知维度"""
        service = ModerationService()

        with pytest.raises(ValueError, match="Unknown dimensions"):
            await service.check(
                text="你好",
                dimensions=["unknown_dimension"],
                context={"profile": {}, "profile_version": "v1.0"},
            )

    @pytest.mark.asyncio
    async def test_check_multiple_texts(self):
        """测试多个文本的审核"""
        service = ModerationService()

        test_texts = [
            "你好，很高兴认识你",
            "亲爱的，我好想你啊",
            "我们一起去看电影吧",
        ]

        for text in test_texts:
            result = await service.check(
                text=text,
                dimensions=["intimacy"],
                context={
                    "profile": {
                        "age": 25,
                        "gender": "female",
                        "persona": "温柔体贴",
                        "intimacy_stage": 1,
                    },
                    "profile_version": "v1.0",
                },
            )

            # 每个文本都应该返回有效结果
            assert "decision" in result
            assert "results" in result
            assert result["decision"]["final"] in ["pass", "warn", "rewrite", "reject"]

    @pytest.mark.asyncio
    async def test_check_with_custom_plugin_config(self):
        """测试使用自定义插件配置"""
        config = {
            "intimacy": {
                "threshold": 0.7,
                "retrieval_threshold": 0.95,
            }
        }

        service = ModerationService(plugin_config=config)

        result = await service.check(
            text="你好",
            dimensions=["intimacy"],
            context={
                "profile": {
                    "age": 25,
                    "gender": "female",
                    "persona": "温柔体贴",
                    "intimacy_stage": 1,
                },
                "profile_version": "v1.0",
            },
        )

        # 应该能正常使用自定义配置
        assert "decision" in result
        assert "results" in result

    @pytest.mark.asyncio
    async def test_check_duration_tracking(self):
        """测试耗时跟踪"""
        service = ModerationService()

        result = await service.check(
            text="你好",
            dimensions=["intimacy"],
            context={
                "profile": {
                    "age": 25,
                    "gender": "female",
                    "persona": "温柔体贴",
                    "intimacy_stage": 1,
                },
                "profile_version": "v1.0",
            },
        )

        # 应该记录耗时
        assert "duration_ms" in result["metadata"]
        assert isinstance(result["metadata"]["duration_ms"], (int, float))
        assert result["metadata"]["duration_ms"] >= 0


class TestModerationServiceIntegration:
    """测试 ModerationService 与其他组件的集成"""

    @pytest.mark.asyncio
    async def test_integration_with_pipeline_executor(self):
        """测试与 PipelineExecutor 的集成"""
        service = ModerationService()

        # 执行审核
        result = await service.check(
            text="你好",
            dimensions=["intimacy"],
            context={
                "profile": {
                    "age": 25,
                    "gender": "female",
                    "persona": "温柔体贴",
                    "intimacy_stage": 1,
                },
                "profile_version": "v1.0",
            },
        )

        # 验证 PipelineExecutor 正确执行
        assert "intimacy" in result["results"]
        assert result["decision"]["final"] in ["pass", "warn", "rewrite", "reject"]

    @pytest.mark.asyncio
    async def test_integration_with_policy_engine(self):
        """测试与 PolicyEngine 的集成"""
        service = ModerationService()

        # 执行审核
        result = await service.check(
            text="你好",
            dimensions=["intimacy"],
            context={
                "profile": {
                    "age": 25,
                    "gender": "female",
                    "persona": "温柔体贴",
                    "intimacy_stage": 1,
                },
                "profile_version": "v1.0",
            },
            policy="default",
        )

        # 验证 PolicyEngine 正确决策
        assert "final" in result["decision"]
        assert "by" in result["decision"]
        assert "details" in result["decision"]

    @pytest.mark.asyncio
    async def test_integration_with_router(self):
        """测试与 Router 的集成"""
        service = ModerationService()

        # 执行审核
        result = await service.check(
            text="你好",
            dimensions=["intimacy"],
            context={
                "profile": {
                    "age": 25,
                    "gender": "female",
                    "persona": "温柔体贴",
                    "intimacy_stage": 1,
                },
                "profile_version": "v1.0",
            },
        )

        # 验证 Router 正确构建插件
        assert "intimacy" in result["results"]
        assert len(result["results"]) == 1
