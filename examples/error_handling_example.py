"""错误处理与降级策略示例

演示如何使用错误处理模块来构建弹性的审核系统。

实现需求 2.6, 5.7:
- 2.6: 第三方 API 失败回退
- 5.7: 画像版本不匹配处理
"""

import asyncio
import logging
from typing import List

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

from moderation_service.plugins.intimacy import IntimacyChecker
from moderation_service.core.profile import ProfileSummaryBuilder, EmbeddingManager
from moderation_service.infrastructure.cache import CacheLayer
from moderation_service.utils.error_handling import (
    SafeProfileSummaryBuilder,
    SafeEmbeddingManager,
    ResilientIntimacyChecker,
)


# Mock embedding function
async def mock_embed_fn(text: str) -> List[float]:
    """模拟 embedding 生成函数"""
    # 在实际应用中，这里会调用真实的 embedding API
    return [0.1] * 1536


async def example_1_profile_version_mismatch():
    """示例 1: 处理画像版本不匹配"""
    print("\n" + "="*60)
    print("示例 1: 画像版本不匹配的降级处理")
    print("="*60)
    
    # 创建安全的画像摘要生成器
    base_builder = ProfileSummaryBuilder()
    safe_builder = SafeProfileSummaryBuilder(base_builder)
    
    profile = {
        "age": 25,
        "gender": "女",
        "persona": "温柔体贴",
        "intimacy_stage": 3
    }
    
    # 尝试使用不存在的版本
    print("\n1. 尝试使用不存在的版本 v99.0:")
    summary = safe_builder.build(profile, "v99.0")
    print(f"生成的摘要:\n{summary}")
    print("✓ 自动降级到可用版本，继续处理")
    
    # 使用正常版本
    print("\n2. 使用正常版本 v1.0:")
    summary = safe_builder.build(profile, "v1.0")
    print(f"生成的摘要:\n{summary}")
    print("✓ 正常处理")


async def example_2_embedding_generation_failure():
    """示例 2: 处理 Embedding 生成失败"""
    print("\n" + "="*60)
    print("示例 2: Embedding 生成失败的降级处理")
    print("="*60)
    
    # 创建会失败的 embedding 函数
    async def failing_embed_fn(text: str) -> List[float]:
        raise Exception("Embedding API 超时")
    
    profile_builder = ProfileSummaryBuilder()
    base_manager = EmbeddingManager(
        embed_fn=failing_embed_fn,
        active_version="v2025_01",
        profile_builder=profile_builder
    )
    safe_manager = SafeEmbeddingManager(base_manager)
    
    profile = {
        "age": 25,
        "gender": "女",
        "persona": "温柔",
        "intimacy_stage": 3
    }
    
    print("\n1. 尝试生成 embedding (会失败):")
    result = await safe_manager.generate_joint_embedding(
        text="你好",
        raw_profile=profile,
        profile_version="v1.0"
    )
    
    if result is None:
        print("✓ Embedding 生成失败，返回 None")
        print("✓ 系统可以跳过向量检索，使用其他评分方式")
    else:
        print("✗ 应该返回 None")


async def example_3_vector_store_unavailable():
    """示例 3: 处理向量库不可用"""
    print("\n" + "="*60)
    print("示例 3: 向量库不可用的降级处理")
    print("="*60)
    
    # 创建基础审核插件（不配置向量库）
    base_checker = IntimacyChecker(
        threshold=0.6,
        retrieval_threshold=0.95,
        vector_store=None,  # 向量库不可用
        cache=None,
        third_party_adapter=None,
        embedding_manager=None,
        embedding_version="v2025_01"
    )
    
    # 创建弹性审核插件
    resilient_checker = ResilientIntimacyChecker(base_checker)
    
    profile = {
        "age": 25,
        "gender": "女",
        "persona": "温柔体贴",
        "intimacy_stage": 3
    }
    
    print("\n1. 执行审核（向量库不可用）:")
    result = await resilient_checker.check(
        text="亲爱的，想你了",
        context={"profile": profile, "profile_version": "v1.0"}
    )
    
    print(f"评分: {result['score']:.2f}")
    print(f"标签: {result['label']}")
    print(f"来源: {result['extra']['source']}")
    print(f"降级信息: {result['extra']['degradation']}")
    print("✓ 跳过向量检索，使用规则引擎评分")


async def example_4_cache_unavailable():
    """示例 4: 处理缓存不可用"""
    print("\n" + "="*60)
    print("示例 4: 缓存不可用的降级处理")
    print("="*60)
    
    # 创建会失败的缓存层
    cache = CacheLayer(redis_url="redis://invalid-host:6379/0")
    
    print("\n1. 尝试从缓存获取数据:")
    result = await cache.get("test_key")
    print(f"结果: {result}")
    print("✓ 缓存不可用，返回 None，不中断流程")
    
    print("\n2. 尝试写入缓存:")
    await cache.set("test_key", {"score": 0.8})
    print("✓ 缓存写入失败，静默失败，不中断流程")


async def example_5_third_party_api_failure():
    """示例 5: 处理第三方 API 失败"""
    print("\n" + "="*60)
    print("示例 5: 第三方 API 失败的降级处理")
    print("="*60)
    
    # 创建会失败的第三方适配器
    from moderation_service.infrastructure.adapters import ThirdPartyAdapter, ThirdPartyAPIError
    
    class FailingAdapter(ThirdPartyAdapter):
        provider = "test_provider"
        model_version = "v1.0"
        
        async def get_intimacy_score(self, text: str, context: dict) -> float:
            raise ThirdPartyAPIError(
                message="API 超时",
                provider="test_provider",
                status_code=504
            )
    
    # 创建审核插件
    base_checker = IntimacyChecker(
        threshold=0.6,
        retrieval_threshold=0.95,
        vector_store=None,
        cache=None,
        third_party_adapter=FailingAdapter(),
        embedding_manager=None,
        embedding_version="v2025_01"
    )
    
    resilient_checker = ResilientIntimacyChecker(base_checker)
    
    profile = {
        "age": 25,
        "gender": "女",
        "persona": "温柔体贴",
        "intimacy_stage": 3
    }
    
    print("\n1. 执行审核（第三方 API 会失败）:")
    result = await resilient_checker.check(
        text="亲爱的，想你了",
        context={"profile": profile, "profile_version": "v1.0"}
    )
    
    print(f"评分: {result['score']:.2f}")
    print(f"标签: {result['label']}")
    print(f"规则评分: {result['extra']['rule']}")
    print(f"第三方评分: {result['extra']['third']}")
    print(f"降级信息: {result['extra']['degradation']}")
    print("✓ 第三方 API 失败，回退到规则引擎评分")


async def example_6_complete_degradation():
    """示例 6: 完整的降级场景"""
    print("\n" + "="*60)
    print("示例 6: 完整的降级场景（所有外部依赖都失败）")
    print("="*60)
    
    # 创建审核插件（所有外部依赖都不可用）
    base_checker = IntimacyChecker(
        threshold=0.6,
        retrieval_threshold=0.95,
        vector_store=None,  # 向量库不可用
        cache=None,  # 缓存不可用
        third_party_adapter=None,  # 第三方 API 不可用
        embedding_manager=None,  # Embedding 管理器不可用
        embedding_version="v2025_01"
    )
    
    resilient_checker = ResilientIntimacyChecker(base_checker)
    
    profile = {
        "age": 25,
        "gender": "女",
        "persona": "温柔体贴",
        "intimacy_stage": 3
    }
    
    print("\n1. 执行审核（所有外部依赖都不可用）:")
    result = await resilient_checker.check(
        text="亲爱的，想你了",
        context={"profile": profile, "profile_version": "v1.0"}
    )
    
    print(f"评分: {result['score']:.2f}")
    print(f"标签: {result['label']}")
    print(f"置信度: {result['extra']['confidence']:.2f}")
    print(f"评分来源:")
    print(f"  - 规则引擎: {result['extra']['rule']}")
    print(f"  - 本地模型: {result['extra']['local']}")
    print(f"  - 第三方 API: {result['extra']['third']}")
    print(f"降级信息: {result['extra']['degradation']}")
    print("✓ 仅使用规则引擎，系统仍能提供审核服务")


async def main():
    """运行所有示例"""
    print("\n" + "="*60)
    print("错误处理与降级策略示例")
    print("="*60)
    
    await example_1_profile_version_mismatch()
    await example_2_embedding_generation_failure()
    await example_3_vector_store_unavailable()
    await example_4_cache_unavailable()
    await example_5_third_party_api_failure()
    await example_6_complete_degradation()
    
    print("\n" + "="*60)
    print("所有示例执行完成")
    print("="*60)
    print("\n关键要点:")
    print("1. 向量库不可用 -> 跳过检索，直接计算评分")
    print("2. 缓存不可用 -> 跳过缓存，直接调用 API")
    print("3. 第三方 API 失败 -> 回退到规则引擎")
    print("4. 画像版本不匹配 -> 使用降级版本")
    print("5. Embedding 生成失败 -> 跳过向量操作")
    print("6. 所有外部依赖失败 -> 仅使用规则引擎")
    print("\n系统在各种故障情况下都能继续提供服务！")


if __name__ == "__main__":
    asyncio.run(main())
