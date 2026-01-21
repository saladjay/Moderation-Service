"""ModerationService 主类 - 库模式入口"""

import logging
import time
from typing import Any

from moderation_service.core.pipeline import PipelineExecutor
from moderation_service.core.policy import PolicyEngine
from moderation_service.core.router import build_plugins
from moderation_service.utils.metrics import global_metrics

logger = logging.getLogger(__name__)


class ModerationService:
    """
    内容审核服务主类

    支持库模式集成，提供统一的审核接口。
    通过依赖注入集成所有核心组件。

    实现需求：
    - 1.1: 定义统一的 ModerationPlugin 抽象接口
    - 1.2: 支持通过配置启用或禁用特定审核插件
    - 1.4: 支持通过配置启用或禁用特定审核插件
    - 1.5: 支持串行或并行执行多个审核插件

    Examples:
        >>> # 基本使用
        >>> service = ModerationService()
        >>> result = await service.check(
        ...     text="你好，很高兴认识你",
        ...     dimensions=["intimacy"],
        ...     context={"profile": {...}, "profile_version": "v1.0"}
        ... )

        >>> # 使用自定义配置
        >>> config = {
        ...     "intimacy": {
        ...         "threshold": 0.7,
        ...         "vector_store": my_vector_store,
        ...         "cache": my_cache,
        ...         "third_party_adapter": my_adapter,
        ...     }
        ... }
        >>> service = ModerationService(plugin_config=config)
        >>> result = await service.check(text="...", dimensions=["intimacy"])
    """

    def __init__(
        self,
        plugin_config: dict[str, Any] | None = None,
        default_policy: str = "default",
        default_dimensions: list[str] | None = None,
    ) -> None:
        """
        初始化审核服务

        通过依赖注入方式集成所有核心组件：
        - PipelineExecutor: 管道执行器
        - PolicyEngine: 策略引擎
        - 插件配置: 用于构建审核插件

        Args:
            plugin_config: 插件配置字典，格式为:
                {
                    "intimacy": {
                        "threshold": 0.6,
                        "retrieval_threshold": 0.95,
                        "vector_store": vector_store_instance,
                        "cache": cache_instance,
                        "third_party_adapter": adapter_instance,
                        "embedding_manager": embedding_manager_instance,
                        "embedding_version": "v2025_01",
                    },
                    "safety": {...},
                }
                如果为 None，插件将使用默认配置
            default_policy: 默认策略名称，当 check 方法未指定时使用
            default_dimensions: 默认审核维度列表，当 check 方法未指定时使用
                               如果为 None，则启用所有已注册的插件

        Examples:
            >>> # 使用默认配置
            >>> service = ModerationService()

            >>> # 使用自定义配置
            >>> service = ModerationService(
            ...     plugin_config={
            ...         "intimacy": {
            ...             "threshold": 0.7,
            ...             "vector_store": my_vector_store,
            ...         }
            ...     },
            ...     default_policy="strict",
            ...     default_dimensions=["intimacy"]
            ... )
        """
        self.plugin_config = plugin_config or {}
        self.default_policy = default_policy
        self.default_dimensions = default_dimensions

        # 初始化核心组件
        self.pipeline_executor = PipelineExecutor()

        logger.info(
            f"ModerationService initialized with "
            f"default_policy={default_policy}, "
            f"default_dimensions={default_dimensions}"
        )

    async def check(
        self,
        text: str,
        dimensions: list[str] | None = None,
        context: dict[str, Any] | None = None,
        policy: str | None = None,
    ) -> dict[str, Any]:
        """
        执行内容审核

        这是库模式的主要入口点，集成了完整的审核流程：
        1. 根据 dimensions 构建审核插件
        2. 创建策略引擎
        3. 通过管道执行器运行所有插件
        4. 返回最终决策和详细结果

        实现需求：
        - 1.1: 定义统一的 ModerationPlugin 抽象接口
        - 1.2: 支持通过配置启用或禁用特定审核插件
        - 1.4: 支持通过配置启用或禁用特定审核插件
        - 1.5: 支持串行或并行执行多个审核插件

        Args:
            text: 待审核文本
            dimensions: 审核维度列表，如 ["intimacy", "safety"]
                       如果为 None，使用 default_dimensions
                       如果 default_dimensions 也为 None，则启用所有已注册的插件
            context: 上下文信息，包含用户画像等
                    {
                        "profile": {
                            "age": 25,
                            "gender": "female",
                            "persona": "温柔体贴",
                            "intimacy_stage": 1,
                        },
                        "profile_version": "v1.0",
                    }
            policy: 策略名称，如果为 None，使用 default_policy

        Returns:
            {
                "decision": {
                    "final": str,        # pass | warn | rewrite | reject
                    "by": str | None,    # 触发决策的插件名称
                    "details": dict      # 触发决策的插件详细结果
                },
                "results": {
                    plugin_name: {
                        "score": float,
                        "label": str,
                        "reason": str,
                        "extra": dict
                    },
                    ...
                },
                "metadata": {
                    "dimensions": list[str],
                    "policy": str,
                    "duration_ms": float,
                }
            }

        Raises:
            ValueError: 当请求的维度不在注册表中时

        Examples:
            >>> # 基本使用
            >>> result = await service.check(
            ...     text="你好，很高兴认识你",
            ...     dimensions=["intimacy"],
            ...     context={"profile": {...}, "profile_version": "v1.0"}
            ... )
            >>> print(result["decision"]["final"])  # "pass"

            >>> # 使用默认维度
            >>> result = await service.check(
            ...     text="你好",
            ...     context={"profile": {...}}
            ... )

            >>> # 指定策略
            >>> result = await service.check(
            ...     text="你好",
            ...     dimensions=["intimacy"],
            ...     context={"profile": {...}},
            ...     policy="strict"
            ... )
        """
        start_time = time.time()

        # 使用默认值
        if dimensions is None:
            dimensions = self.default_dimensions
        if policy is None:
            policy = self.default_policy
        if context is None:
            context = {}

        logger.info(
            f"Starting moderation check: "
            f"text_length={len(text)}, "
            f"dimensions={dimensions}, "
            f"policy={policy}"
        )

        try:
            # 1. 构建审核插件
            plugins = build_plugins(dimensions=dimensions, config=self.plugin_config)
            logger.debug(f"Built {len(plugins)} plugins: {[p.name for p in plugins]}")

            # 2. 创建策略引擎
            policy_engine = PolicyEngine(policy_name=policy)

            # 3. 执行审核管道
            decision, results = await self.pipeline_executor.run(
                text=text,
                context=context,
                plugins=plugins,
                policy_engine=policy_engine,
            )

            # 4. 计算耗时
            duration_ms = (time.time() - start_time) * 1000
            
            # 5. 记录指标
            global_metrics.record_request(duration_ms)
            global_metrics.record_decision(decision["final"])

            # 6. 构建响应
            response = {
                "decision": decision,
                "results": results,
                "metadata": {
                    "dimensions": dimensions or [],
                    "policy": policy,
                    "duration_ms": round(duration_ms, 2),
                },
            }

            logger.info(
                f"Moderation check completed: "
                f"final={decision['final']}, "
                f"by={decision['by']}, "
                f"duration_ms={duration_ms:.2f}"
            )

            return response

        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            global_metrics.record_request(duration_ms)
            logger.error(
                f"Moderation check failed: {e}, "
                f"duration_ms={duration_ms:.2f}",
                exc_info=True,
            )
            raise
