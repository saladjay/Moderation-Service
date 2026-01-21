"""启动 FastAPI 服务器的便捷脚本"""

import logging
import os

import uvicorn

from moderation_service.api import MockThirdPartyAdapter, create_app
from moderation_service.infrastructure.cache import CacheLayer

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)

logger = logging.getLogger(__name__)


def main():
    """启动服务器"""
    # 从环境变量读取配置
    host = os.getenv("API_HOST", "0.0.0.0")
    port = int(os.getenv("API_PORT", "8000"))
    redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    openai_api_key = os.getenv("OPENAI_API_KEY")

    logger.info("Starting Moderation Service API...")
    logger.info(f"Host: {host}")
    logger.info(f"Port: {port}")
    logger.info(f"Redis URL: {redis_url}")

    # 创建缓存层
    cache = CacheLayer(redis_url)

    # 创建适配器
    if openai_api_key:
        logger.info("Using OpenAI adapter")
        from moderation_service.api import OpenAIAdapter

        adapter = OpenAIAdapter(
            api_key=openai_api_key,
            model="gpt-4",
            cache=cache,
        )
    else:
        logger.info("Using Mock adapter (set OPENAI_API_KEY to use OpenAI)")
        adapter = MockThirdPartyAdapter(default_score=0.5)

    # 配置插件
    plugin_config = {
        "intimacy": {
            "threshold": 0.6,
            "third_party_adapter": adapter,
            "cache": cache,
        }
    }

    # 创建应用
    app = create_app(
        plugin_config=plugin_config,
        default_policy="default",
        default_dimensions=["intimacy"],
    )

    logger.info("Application configured successfully")
    logger.info(f"API documentation: http://{host}:{port}/docs")
    logger.info(f"Health check: http://{host}:{port}/moderation/health")

    # 启动服务器
    uvicorn.run(
        app,
        host=host,
        port=port,
        log_level="info",
    )


if __name__ == "__main__":
    main()
