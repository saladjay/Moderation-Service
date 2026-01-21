"""API 模块 - FastAPI 路由和服务模式接口"""

from moderation_service.api.adapters import MockThirdPartyAdapter, OpenAIAdapter
from moderation_service.api.app import app, create_app
from moderation_service.api.models import (
    Decision,
    ErrorResponse,
    Metadata,
    ModerationRequest,
    ModerationResponse,
    PluginResult,
)
from moderation_service.api.routes import router

__all__ = [
    "app",
    "create_app",
    "router",
    "ModerationRequest",
    "ModerationResponse",
    "Decision",
    "PluginResult",
    "Metadata",
    "ErrorResponse",
    "OpenAIAdapter",
    "MockThirdPartyAdapter",
]
