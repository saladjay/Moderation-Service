"""ModerationService 库模式使用示例"""

import asyncio
from moderation_service.core import ModerationService


async def example_basic_usage():
    """示例 1: 基本使用"""
    print("=== 示例 1: 基本使用 ===\n")
    
    # 创建服务实例（使用默认配置）
    service = ModerationService()
    
    # 执行审核
    result = await service.check(
        text="你好，很高兴认识你",
        dimensions=["intimacy"],
        context={
            "profile": {
                "age": 25,
                "gender": "female",
                "persona": "温柔体贴",
                "intimacy_stage": 1,
            },
            "profile_version": "v1.0",
        },
    )
    
    # 显示结果
    print(f"最终决策: {result['decision']['final']}")
    print(f"触发插件: {result['decision']['by']}")
    print(f"耗时: {result['metadata']['duration_ms']:.2f}ms")
    print(f"\n详细结果:")
    for plugin_name, plugin_result in result['results'].items():
        print(f"  {plugin_name}:")
        print(f"    score: {plugin_result['score']:.2f}")
        print(f"    label: {plugin_result['label']}")
        print(f"    reason: {plugin_result['reason']}")
    print()


async def example_with_custom_config():
    """示例 2: 使用自定义配置"""
    print("=== 示例 2: 使用自定义配置 ===\n")
    
    # 自定义插件配置
    config = {
        "intimacy": {
            "threshold": 0.7,  # 更严格的阈值
            "retrieval_threshold": 0.95,
        }
    }
    
    # 创建服务实例
    service = ModerationService(
        plugin_config=config,
        default_policy="default",
        default_dimensions=["intimacy"],
    )
    
    # 测试多个文本
    test_texts = [
        "你好，很高兴认识你",
        "亲爱的，我好想你啊",
        "我们一起去看电影吧",
    ]
    
    for i, text in enumerate(test_texts, 1):
        print(f"测试 {i}: {text}")
        result = await service.check(
            text=text,
            context={
                "profile": {
                    "age": 25,
                    "gender": "female",
                    "persona": "温柔体贴",
                    "intimacy_stage": 1,
                },
                "profile_version": "v1.0",
            },
        )
        print(f"  决策: {result['decision']['final']}")
        print(f"  评分: {result['results']['intimacy']['score']:.2f}")
        print()


async def example_with_dependency_injection():
    """示例 3: 使用依赖注入（完整配置）"""
    print("=== 示例 3: 使用依赖注入 ===\n")
    
    # 注意：这个示例展示了如何注入依赖，但实际运行需要真实的组件实例
    # 在实际使用中，你需要创建 VectorStore、CacheLayer、ThirdPartyAdapter 等实例
    
    print("在实际使用中，你可以这样注入依赖：")
    print("""
    from moderation_service.core import ModerationService
    from moderation_service.infrastructure import VectorStore, CacheLayer
    from moderation_service.core import EmbeddingManager, ProfileSummaryBuilder
    
    # 创建依赖组件
    vector_store = QdrantVectorStore(url="http://localhost:6333")
    cache = CacheLayer(redis_url="redis://localhost:6379/0")
    embedding_manager = EmbeddingManager(...)
    third_party_adapter = MyThirdPartyAdapter(...)
    
    # 配置插件
    config = {
        "intimacy": {
            "threshold": 0.6,
            "retrieval_threshold": 0.95,
            "vector_store": vector_store,
            "cache": cache,
            "embedding_manager": embedding_manager,
            "third_party_adapter": third_party_adapter,
            "embedding_version": "v2025_01",
        }
    }
    
    # 创建服务
    service = ModerationService(plugin_config=config)
    
    # 使用服务
    result = await service.check(
        text="你好",
        dimensions=["intimacy"],
        context={"profile": {...}, "profile_version": "v1.0"}
    )
    """)
    print()


async def example_multiple_dimensions():
    """示例 4: 多维度审核（未来扩展）"""
    print("=== 示例 4: 多维度审核（未来扩展） ===\n")
    
    print("当系统支持多个审核维度时，可以这样使用：")
    print("""
    service = ModerationService()
    
    # 同时启用多个审核维度
    result = await service.check(
        text="你好，很高兴认识你",
        dimensions=["intimacy", "safety", "anthro"],
        context={"profile": {...}, "profile_version": "v1.0"}
    )
    
    # 结果会包含所有维度的审核结果
    print(result['results'])
    # {
    #     "intimacy": {"score": 0.3, "label": "pass", ...},
    #     "safety": {"score": 0.1, "label": "pass", ...},
    #     "anthro": {"score": 0.8, "label": "pass", ...},
    # }
    
    # 策略引擎会根据所有维度的结果做出最终决策
    print(result['decision'])
    # {"final": "pass", "by": None, "details": {}}
    """)
    print()


async def example_error_handling():
    """示例 5: 错误处理"""
    print("=== 示例 5: 错误处理 ===\n")
    
    service = ModerationService()
    
    # 测试未知维度
    try:
        result = await service.check(
            text="你好",
            dimensions=["unknown_dimension"],
            context={"profile": {}, "profile_version": "v1.0"},
        )
    except ValueError as e:
        print(f"捕获到预期的错误: {e}")
    
    print()


async def main():
    """运行所有示例"""
    await example_basic_usage()
    await example_with_custom_config()
    await example_with_dependency_injection()
    await example_multiple_dimensions()
    await example_error_handling()
    
    print("=== 所有示例完成 ===")


if __name__ == "__main__":
    asyncio.run(main())
