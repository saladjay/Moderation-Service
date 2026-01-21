"""FastAPI 服务模式使用示例"""

import asyncio
import logging

from moderation_service.api import MockThirdPartyAdapter, OpenAIAdapter, create_app
from moderation_service.infrastructure.cache import CacheLayer

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)

logger = logging.getLogger(__name__)


async def example_with_mock_adapter():
    """使用模拟适配器的示例"""
    logger.info("=== Example 1: Using Mock Adapter ===")

    # 1. 创建模拟适配器
    mock_adapter = MockThirdPartyAdapter(default_score=0.5)

    # 2. 配置插件
    plugin_config = {
        "intimacy": {
            "threshold": 0.6,
            "third_party_adapter": mock_adapter,
        }
    }

    # 3. 创建 FastAPI 应用
    app = create_app(
        plugin_config=plugin_config,
        default_policy="default",
        default_dimensions=["intimacy"],
    )

    logger.info("FastAPI app created with mock adapter")
    logger.info("You can now run: uvicorn moderation_service.api.app:app --reload")
    logger.info("Then test with: curl -X POST http://localhost:8000/moderation/check ...")


async def example_with_openai_adapter():
    """使用 OpenAI 适配器的示例（需要 API key）"""
    logger.info("=== Example 2: Using OpenAI Adapter ===")

    # 注意：这里需要真实的 OpenAI API key
    # 在生产环境中，应该从环境变量或配置文件读取
    api_key = "sk-your-api-key-here"  # 替换为真实的 API key

    # 1. 创建缓存层
    cache = CacheLayer("redis://localhost:6379/0")

    # 2. 创建 OpenAI 适配器（集成缓存）
    openai_adapter = OpenAIAdapter(
        api_key=api_key,
        model="gpt-4",
        cache=cache,
    )

    # 3. 配置插件
    plugin_config = {
        "intimacy": {
            "threshold": 0.6,
            "third_party_adapter": openai_adapter,
            "cache": cache,
        }
    }

    # 4. 创建 FastAPI 应用
    app = create_app(
        plugin_config=plugin_config,
        default_policy="default",
        default_dimensions=["intimacy"],
    )

    logger.info("FastAPI app created with OpenAI adapter")
    logger.info("Cache enabled for cost optimization")


async def example_api_request():
    """演示如何调用 API"""
    logger.info("=== Example 3: API Request Example ===")

    # 使用 httpx 或 curl 调用 API
    example_request = {
        "text": "你好，很高兴认识你",
        "dimensions": ["intimacy"],
        "context": {
            "profile": {
                "age": 25,
                "gender": "female",
                "persona": "温柔体贴",
                "intimacy_stage": 1,
            },
            "profile_version": "v1.0",
        },
        "policy": "default",
    }

    logger.info("Example request:")
    logger.info(f"{example_request}")

    logger.info("\nCurl command:")
    logger.info(
        """
curl -X POST "http://localhost:8000/moderation/check" \\
     -H "Content-Type: application/json" \\
     -d '{
           "text": "你好，很高兴认识你",
           "dimensions": ["intimacy"],
           "context": {
             "profile": {
               "age": 25,
               "gender": "female",
               "persona": "温柔体贴",
               "intimacy_stage": 1
             },
             "profile_version": "v1.0"
           },
           "policy": "default"
         }'
"""
    )

    logger.info("\nExpected response:")
    logger.info(
        """
{
  "decision": {
    "final": "pass",
    "by": null,
    "details": {}
  },
  "results": {
    "intimacy": {
      "score": 0.3,
      "label": "pass",
      "reason": "intimacy_score=0.30",
      "extra": {
        "rule": 0.2,
        "local": null,
        "third": 0.4,
        "source": "computed"
      }
    }
  },
  "metadata": {
    "dimensions": ["intimacy"],
    "policy": "default",
    "duration_ms": 125.5
  }
}
"""
    )


async def example_with_custom_config():
    """使用自定义配置的完整示例"""
    logger.info("=== Example 4: Complete Setup with Custom Config ===")

    # 1. 创建所有依赖
    cache = CacheLayer("redis://localhost:6379/0")
    mock_adapter = MockThirdPartyAdapter(default_score=0.5)

    # 2. 配置多个插件（未来可以添加更多维度）
    plugin_config = {
        "intimacy": {
            "threshold": 0.7,  # 更严格的阈值
            "retrieval_threshold": 0.95,
            "third_party_adapter": mock_adapter,
            "cache": cache,
        },
        # 未来可以添加其他维度
        # "safety": {...},
        # "anthro": {...},
    }

    # 3. 创建应用
    app = create_app(
        plugin_config=plugin_config,
        default_policy="strict",  # 使用严格策略
        default_dimensions=["intimacy"],
    )

    logger.info("FastAPI app created with custom config")
    logger.info("- Threshold: 0.7 (stricter)")
    logger.info("- Policy: strict")
    logger.info("- Cache: enabled")


async def main():
    """运行所有示例"""
    await example_with_mock_adapter()
    print("\n" + "=" * 80 + "\n")

    await example_with_openai_adapter()
    print("\n" + "=" * 80 + "\n")

    await example_api_request()
    print("\n" + "=" * 80 + "\n")

    await example_with_custom_config()
    print("\n" + "=" * 80 + "\n")

    logger.info("All examples completed!")
    logger.info("\nTo start the server, run:")
    logger.info("  uvicorn moderation_service.api.app:app --reload")
    logger.info("\nOr with custom host/port:")
    logger.info("  uvicorn moderation_service.api.app:app --host 0.0.0.0 --port 8000")
    logger.info("\nAPI documentation will be available at:")
    logger.info("  http://localhost:8000/docs (Swagger UI)")
    logger.info("  http://localhost:8000/redoc (ReDoc)")


if __name__ == "__main__":
    asyncio.run(main())
