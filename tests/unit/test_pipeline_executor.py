"""PipelineExecutor 单元测试"""

import pytest
from moderation_service.core.pipeline import PipelineExecutor
from moderation_service.core.policy import PolicyEngine
from moderation_service.plugins.base import ModerationPlugin


class MockPlugin(ModerationPlugin):
    """测试用的 Mock 插件"""

    def __init__(self, name: str, label: str, score: float = 0.5):
        self.name = name
        self._label = label
        self._score = score

    async def check(self, text: str, context: dict) -> dict:
        return {
            "score": self._score,
            "label": self._label,
            "reason": f"{self.name} check",
            "extra": {"source": "mock"},
        }


@pytest.mark.asyncio
async def test_pipeline_executor_single_plugin():
    """测试单个插件的执行"""
    executor = PipelineExecutor()
    policy_engine = PolicyEngine()

    plugin = MockPlugin("test_plugin", "pass", 0.3)
    plugins = [plugin]

    decision, results = await executor.run(
        text="test text", context={}, plugins=plugins, policy_engine=policy_engine
    )

    # 验证结果包含插件输出
    assert "test_plugin" in results
    assert results["test_plugin"]["label"] == "pass"
    assert results["test_plugin"]["score"] == 0.3

    # 验证决策
    assert decision["final"] == "pass"
    assert decision["by"] is None


@pytest.mark.asyncio
async def test_pipeline_executor_multiple_plugins():
    """测试多个插件的串行执行"""
    executor = PipelineExecutor()
    policy_engine = PolicyEngine()

    plugins = [
        MockPlugin("plugin1", "pass", 0.2),
        MockPlugin("plugin2", "warn", 0.6),
        MockPlugin("plugin3", "pass", 0.3),
    ]

    decision, results = await executor.run(
        text="test text", context={}, plugins=plugins, policy_engine=policy_engine
    )

    # 验证所有插件都被执行
    assert len(results) == 3
    assert "plugin1" in results
    assert "plugin2" in results
    assert "plugin3" in results

    # 验证决策（warn 优先级高于 pass）
    assert decision["final"] == "warn"
    assert decision["by"] == "plugin2"


@pytest.mark.asyncio
async def test_pipeline_executor_reject_priority():
    """测试 reject 决策的最高优先级"""
    executor = PipelineExecutor()
    policy_engine = PolicyEngine()

    plugins = [
        MockPlugin("plugin1", "pass", 0.2),
        MockPlugin("plugin2", "reject", 0.9),
        MockPlugin("plugin3", "rewrite", 0.7),
    ]

    decision, results = await executor.run(
        text="test text", context={}, plugins=plugins, policy_engine=policy_engine
    )

    # 验证所有插件都被执行（串行执行不会短路）
    assert len(results) == 3

    # 验证 reject 优先级最高
    assert decision["final"] == "reject"
    assert decision["by"] == "plugin2"


@pytest.mark.asyncio
async def test_pipeline_executor_empty_plugins():
    """测试空插件列表"""
    executor = PipelineExecutor()
    policy_engine = PolicyEngine()

    decision, results = await executor.run(
        text="test text", context={}, plugins=[], policy_engine=policy_engine
    )

    # 验证空结果
    assert len(results) == 0

    # 验证默认决策为 pass
    assert decision["final"] == "pass"
    assert decision["by"] is None


@pytest.mark.asyncio
async def test_pipeline_executor_with_context():
    """测试上下文传递"""
    executor = PipelineExecutor()
    policy_engine = PolicyEngine()

    # 创建一个会检查上下文的插件
    class ContextCheckPlugin(ModerationPlugin):
        name = "context_checker"

        async def check(self, text: str, context: dict) -> dict:
            # 验证上下文被正确传递
            assert "profile" in context
            assert context["profile"]["age"] == 25
            return {
                "score": 0.5,
                "label": "pass",
                "reason": "context ok",
                "extra": {},
            }

    plugin = ContextCheckPlugin()
    context = {"profile": {"age": 25, "gender": "female"}}

    decision, results = await executor.run(
        text="test text", context=context, plugins=[plugin], policy_engine=policy_engine
    )

    # 验证执行成功
    assert "context_checker" in results
    assert decision["final"] == "pass"
