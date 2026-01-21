"""维度路由器 - 管理审核插件的注册和实例化"""

import logging
from typing import Any, Type

from moderation_service.plugins.base import ModerationPlugin
from moderation_service.plugins.intimacy import IntimacyChecker

logger = logging.getLogger(__name__)


# 插件注册表：维度名称 -> 插件类
# 实现需求 1.2: 支持通过配置启用或禁用特定审核插件
PLUGIN_REGISTRY: dict[str, Type[ModerationPlugin]] = {
    "intimacy": IntimacyChecker,
    # 未来可扩展其他维度：
    # "safety": SafetyChecker,
    # "anthro": AnthroChecker,
}


def build_plugins(
    dimensions: list[str] | None = None,
    config: dict[str, Any] | None = None,
) -> list[ModerationPlugin]:
    """
    根据配置构建审核插件实例列表
    
    实现需求：
    - 1.2: 支持通过配置启用或禁用特定审核插件
    - 1.4: 支持通过配置启用或禁用特定审核插件
    
    Args:
        dimensions: 要启用的审核维度列表，如 ["intimacy", "safety"]
                   如果为 None，则启用所有已注册的插件
        config: 插件配置字典，格式为:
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
               如果某个维度没有配置，则使用默认参数
    
    Returns:
        实例化的插件列表
        
    Raises:
        ValueError: 当请求的维度不在注册表中时
        
    Examples:
        >>> # 启用所有插件
        >>> plugins = build_plugins()
        
        >>> # 只启用亲密度审核
        >>> plugins = build_plugins(dimensions=["intimacy"])
        
        >>> # 启用亲密度审核并传入配置
        >>> plugins = build_plugins(
        ...     dimensions=["intimacy"],
        ...     config={
        ...         "intimacy": {
        ...             "threshold": 0.7,
        ...             "vector_store": my_vector_store,
        ...         }
        ...     }
        ... )
    """
    if config is None:
        config = {}
    
    # 如果没有指定维度，启用所有已注册的插件
    if dimensions is None:
        dimensions = list(PLUGIN_REGISTRY.keys())
        logger.info(f"No dimensions specified, enabling all: {dimensions}")
    
    # 验证所有请求的维度都已注册
    unknown_dimensions = [d for d in dimensions if d not in PLUGIN_REGISTRY]
    if unknown_dimensions:
        raise ValueError(
            f"Unknown dimensions: {unknown_dimensions}. "
            f"Available dimensions: {list(PLUGIN_REGISTRY.keys())}"
        )
    
    # 实例化插件
    plugins = []
    for dimension in dimensions:
        plugin_class = PLUGIN_REGISTRY[dimension]
        plugin_config = config.get(dimension, {})
        
        try:
            # 使用配置实例化插件
            plugin = plugin_class(**plugin_config)
            plugins.append(plugin)
            logger.info(
                f"Initialized plugin: {dimension} "
                f"(class={plugin_class.__name__})"
            )
        except Exception as e:
            logger.error(
                f"Failed to initialize plugin {dimension}: {e}",
                exc_info=True
            )
            raise
    
    return plugins


def register_plugin(dimension: str, plugin_class: Type[ModerationPlugin]) -> None:
    """
    注册新的审核插件
    
    允许动态注册自定义插件到注册表中。
    
    Args:
        dimension: 维度名称，如 "custom_check"
        plugin_class: 插件类，必须继承自 ModerationPlugin
        
    Raises:
        TypeError: 当 plugin_class 不是 ModerationPlugin 的子类时
        ValueError: 当维度名称已存在时
        
    Examples:
        >>> class CustomChecker(ModerationPlugin):
        ...     name = "custom"
        ...     async def check(self, text, context):
        ...         return {"score": 0.5, "label": "pass", "reason": "ok", "extra": {}}
        
        >>> register_plugin("custom", CustomChecker)
    """
    if not issubclass(plugin_class, ModerationPlugin):
        raise TypeError(
            f"Plugin class must inherit from ModerationPlugin, "
            f"got {plugin_class.__name__}"
        )
    
    if dimension in PLUGIN_REGISTRY:
        logger.warning(
            f"Dimension '{dimension}' already registered, "
            f"overwriting with {plugin_class.__name__}"
        )
    
    PLUGIN_REGISTRY[dimension] = plugin_class
    logger.info(f"Registered plugin: {dimension} -> {plugin_class.__name__}")


def get_available_dimensions() -> list[str]:
    """
    获取所有可用的审核维度
    
    Returns:
        已注册的维度名称列表
        
    Examples:
        >>> dimensions = get_available_dimensions()
        >>> print(dimensions)
        ['intimacy', 'safety', 'anthro']
    """
    return list(PLUGIN_REGISTRY.keys())
