"""PipelineExecutor 使用示例"""

import asyncio
from moderation_service.core.pipeline import PipelineExecutor
from moderation_service.core.policy import PolicyEngine
from moderation_service.plugins.intimacy import IntimacyChecker


async def main():
    """演示 PipelineExecutor 的基本使用"""

    # 1. 创建策略引擎
    policy_engine = PolicyEngine(policy_name="default")

    # 2. 创建审核插件列表
    # 注意：这里为了演示，创建了一个简化的 IntimacyChecker
    # 实际使用时需要提供完整的依赖（vector_store, cache, adapter 等）
    intimacy_checker = IntimacyChecker(
        threshold=0.6,
        vector_store=None,  # 简化示例，实际需要提供
        cache=None,  # 简化示例，实际需要提供
        third_party_adapter=None,  # 可选
    )

    plugins = [intimacy_checker]

    # 3. 创建管道执行器
    executor = PipelineExecutor()

    # 4. 准备审核内容和上下文
    text = "你好，很高兴认识你"
    context = {
        "profile": {
            "age": 25,
            "gender": "female",
            "persona": "温柔体贴的女友",
            "intimacy_stage": 3,
        },
        "profile_version": "v1.0",
    }

    # 5. 执行审核管道
    print("执行审核管道...")
    decision, results = await executor.run(
        text=text, context=context, plugins=plugins, policy_engine=policy_engine
    )

    # 6. 输出结果
    print("\n=== 审核结果 ===")
    print(f"最终决策: {decision['final']}")
    print(f"触发插件: {decision['by']}")
    print(f"\n详细结果:")
    for plugin_name, result in results.items():
        print(f"\n插件: {plugin_name}")
        print(f"  评分: {result['score']:.2f}")
        print(f"  标签: {result['label']}")
        print(f"  原因: {result['reason']}")
        if result.get("extra"):
            print(f"  额外信息: {result['extra']}")


if __name__ == "__main__":
    asyncio.run(main())
