"""核心模块 - 包含服务主类、管道执行器、策略引擎等"""

from moderation_service.core.profile import ProfileSummaryBuilder, EmbeddingManager
from moderation_service.core.policy import PolicyEngine
from moderation_service.core.pipeline import PipelineExecutor
from moderation_service.core.router import (
    PLUGIN_REGISTRY,
    build_plugins,
    register_plugin,
    get_available_dimensions,
)
from moderation_service.core.service import ModerationService

__all__ = [
    "ModerationService",
    "ProfileSummaryBuilder",
    "EmbeddingManager",
    "PolicyEngine",
    "PipelineExecutor",
    "PLUGIN_REGISTRY",
    "build_plugins",
    "register_plugin",
    "get_available_dimensions",
]
