"""ModerationPlugin 抽象基类"""

from abc import ABC, abstractmethod
from typing import Any


class ModerationPlugin(ABC):
    """
    审核插件抽象基类

    所有审核插件必须实现此接口。
    """

    name: str  # 插件名称，如 "intimacy"

    @abstractmethod
    async def check(self, text: str, context: dict[str, Any]) -> dict[str, Any]:
        """
        执行审核检查

        Args:
            text: 待审核文本
            context: 上下文信息，包含用户画像等

        Returns:
            {
                "score": float,      # 0~1 之间的评分
                "label": str,        # pass | warn | rewrite | reject
                "reason": str,       # 决策原因
                "extra": dict        # 额外信息
            }
        """
        pass
