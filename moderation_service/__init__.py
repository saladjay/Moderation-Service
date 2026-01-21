"""
Moderation Service - 可扩展的内容审核库

支持多维度内容审核，包括亲密度审核、安全内容审核等。
采用向量检索技术复用历史审核结果，降低成本并提升效率。
"""

__version__ = "0.1.0"

from moderation_service.core.service import ModerationService
from moderation_service.plugins.base import ModerationPlugin

__all__ = ["ModerationService", "ModerationPlugin"]
