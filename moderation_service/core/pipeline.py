"""管道执行器实现"""

from typing import Any

from moderation_service.plugins.base import ModerationPlugin
from moderation_service.core.policy import PolicyEngine


class PipelineExecutor:
    """
    管道执行器

    负责串行执行多个审核插件，并通过策略引擎做出最终决策。
    """

    async def run(
        self,
        text: str,
        context: dict[str, Any],
        plugins: list[ModerationPlugin],
        policy_engine: PolicyEngine,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        """
        执行审核管道

        按顺序串行执行所有审核插件，收集每个插件的结果，
        然后通过策略引擎做出最终决策。

        Args:
            text: 待审核文本
            context: 上下文信息，包含用户画像等
            plugins: 审核插件列表，按顺序执行
            policy_engine: 策略引擎实例

        Returns:
            (decision, results) 元组
            - decision: 策略引擎的最终决策
                {
                    "final": str,        # pass | warn | rewrite | reject
                    "by": str | None,    # 触发决策的插件名称
                    "details": dict      # 触发决策的插件详细结果
                }
            - results: 所有插件的审核结果
                {
                    plugin_name: {
                        "score": float,
                        "label": str,
                        "reason": str,
                        "extra": dict
                    },
                    ...
                }
        """
        results: dict[str, dict[str, Any]] = {}

        # 串行执行所有插件
        for plugin in plugins:
            result = await plugin.check(text, context)
            results[plugin.name] = result

        # 通过策略引擎做出最终决策
        decision = policy_engine.decide(results)

        return decision, results
