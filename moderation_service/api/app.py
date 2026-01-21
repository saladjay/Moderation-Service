"""FastAPI 应用主入口"""

import logging
from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from moderation_service.api.routes import moderation_exception_handler, router
from moderation_service.core.service import ModerationService

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    应用生命周期管理

    在应用启动时初始化 ModerationService，在关闭时清理资源
    """
    logger.info("Starting Moderation Service API...")

    # 初始化 ModerationService
    # 注意：这里使用默认配置，实际部署时应该从配置文件或环境变量加载
    app.state.moderation_service = ModerationService(
        plugin_config=None,  # 使用默认配置
        default_policy="default",
        default_dimensions=["intimacy"],  # 默认启用亲密度审核
    )

    logger.info("ModerationService initialized")

    yield

    # 清理资源
    logger.info("Shutting down Moderation Service API...")


def create_app(
    plugin_config: dict[str, Any] | None = None,
    default_policy: str = "default",
    default_dimensions: list[str] | None = None,
) -> FastAPI:
    """
    创建 FastAPI 应用

    Args:
        plugin_config: 插件配置，如果为 None 则使用默认配置
        default_policy: 默认策略名称
        default_dimensions: 默认审核维度列表

    Returns:
        FastAPI 应用实例

    Examples:
        >>> # 使用默认配置
        >>> app = create_app()

        >>> # 使用自定义配置
        >>> app = create_app(
        ...     plugin_config={
        ...         "intimacy": {
        ...             "threshold": 0.7,
        ...             "vector_store": my_vector_store,
        ...         }
        ...     },
        ...     default_policy="strict",
        ...     default_dimensions=["intimacy", "safety"]
        ... )
    """
    # 创建 FastAPI 应用
    app = FastAPI(
        title="Moderation Service API",
        description="""
        可扩展的内容审核服务 API

        支持多维度内容审核，包括：
        - 亲密度审核（Intimacy）
        - 安全内容审核（Safety，未来）
        - 拟人度审核（Anthro，未来）

        核心特性：
        - 基于向量检索的历史样本复用
        - 多层次评分融合（规则 + 本地模型 + 第三方 API）
        - 灵活的策略引擎
        - 用户画像版本化管理
        """,
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    # 配置 CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # 生产环境应该限制具体的域名
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 注册路由
    app.include_router(router)

    # 注册全局异常处理器
    app.add_exception_handler(Exception, moderation_exception_handler)

    # 在 lifespan 中初始化服务时使用传入的配置
    @asynccontextmanager
    async def custom_lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
        logger.info("Starting Moderation Service API...")

        # 使用传入的配置初始化 ModerationService
        app.state.moderation_service = ModerationService(
            plugin_config=plugin_config,
            default_policy=default_policy,
            default_dimensions=default_dimensions,
        )

        logger.info("ModerationService initialized")

        yield

        logger.info("Shutting down Moderation Service API...")

    # 替换 lifespan
    app.router.lifespan_context = custom_lifespan

    return app


# 默认应用实例（用于 uvicorn 直接启动）
app = create_app()


if __name__ == "__main__":
    import uvicorn

    # 配置日志
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )

    # 启动服务
    uvicorn.run(
        "moderation_service.api.app:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info",
    )
