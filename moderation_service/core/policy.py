"""策略引擎实现"""

from typing import Any


class PolicyEngine:
    """
    策略引擎

    根据审核插件结果做出最终决策，支持可配置的策略规则。
    """

    def __init__(self, policy_name: str = "default"):
        """
        初始化策略引擎

        Args:
            policy_name: 策略名称，用于未来支持不同的策略配置
        """
        self.policy_name = policy_name

    def decide(self, results: dict[str, dict[str, Any]]) -> dict[str, Any]:
        """
        根据所有审核结果做出最终决策

        决策优先级：reject > rewrite > warn > pass
        - 如果任一插件返回 reject，最终决策为 reject
        - 如果任一插件返回 rewrite 且无 reject，最终决策为 rewrite
        - 如果任一插件返回 warn 且无 reject/rewrite，最终决策为 warn
        - 如果所有插件返回 pass，最终决策为 pass

        Args:
            results: 审核结果字典，格式为 {plugin_name: plugin_result}
                    每个 plugin_result 包含 score, label, reason, extra 字段

        Returns:
            {
                "final": str,        # pass | warn | rewrite | reject
                "by": str | None,    # 触发决策的插件名称，pass 时为 None
                "details": dict      # 触发决策的插件详细结果
            }
        """
        # 优先级：reject > rewrite > warn > pass
        # 按优先级顺序检查所有插件结果

        # 检查 reject
        for name, res in results.items():
            if res.get("label") == "reject":
                return {"final": "reject", "by": name, "details": res}

        # 检查 rewrite
        for name, res in results.items():
            if res.get("label") == "rewrite":
                return {"final": "rewrite", "by": name, "details": res}

        # 检查 warn
        for name, res in results.items():
            if res.get("label") == "warn":
                return {"final": "warn", "by": name, "details": res}

        # 所有插件都是 pass
        return {"final": "pass", "by": None, "details": {}}
