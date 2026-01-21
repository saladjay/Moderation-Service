"""路由器与管道执行器集成示例"""

import asyncio
from moderation_service.core.router import build_plugins
from moderation_service.core.pipeline import PipelineExecutor
from moderation_service.core.policy import PolicyEngine


async def main():
    """演示路由器与管道执行器的集成"""
    print("=== 路由器与管道执行器集成示例 ===\n")
    
    # 1. 使用路由器构建插件
    print("步骤 1: 使用路由器构建插件")
    config = {
        "intimacy": {
            "threshold": 0.6,
            "retrieval_threshold": 0.95,
        }
    }
    plugins = build_plugins(dimensions=["intimacy"], config=config)
    print(f"构建了 {len(plugins)} 个插件: {[p.name for p in plugins]}\n")
    
    # 2. 创建策略引擎
    print("步骤 2: 创建策略引擎")
    policy_engine = PolicyEngine(policy_name="default")
    print(f"策略引擎: {policy_engine.policy_name}\n")
    
    # 3. 创建管道执行器
    print("步骤 3: 创建管道执行器")
    executor = PipelineExecutor()
    print("管道执行器已创建\n")
    
    # 4. 执行审核
    print("步骤 4: 执行审核")
    test_cases = [
        {
            "text": "你好，很高兴认识你",
            "context": {
                "profile": {
                    "age": 25,
                    "gender": "female",
                    "persona": "温柔体贴",
                    "intimacy_stage": 1,
                },
                "profile_version": "v1.0",
            }
        },
        {
            "text": "亲爱的，我好想你啊，想抱抱你",
            "context": {
                "profile": {
                    "age": 25,
                    "gender": "female",
                    "persona": "温柔体贴",
                    "intimacy_stage": 1,
                },
                "profile_version": "v1.0",
            }
        },
    ]
    
    for i, test_case in enumerate(test_cases, 1):
        print(f"\n测试用例 {i}:")
        print(f"  文本: {test_case['text']}")
        
        # 执行管道
        decision, results = await executor.run(
            text=test_case["text"],
            context=test_case["context"],
            plugins=plugins,
            policy_engine=policy_engine,
        )
        
        # 显示结果
        print(f"\n  审核结果:")
        for plugin_name, result in results.items():
            print(f"    {plugin_name}:")
            print(f"      score: {result['score']:.2f}")
            print(f"      label: {result['label']}")
            print(f"      reason: {result['reason']}")
        
        print(f"\n  最终决策:")
        print(f"    final: {decision['final']}")
        print(f"    by: {decision['by']}")
        print("-" * 60)
    
    print("\n=== 集成示例完成 ===")


if __name__ == "__main__":
    asyncio.run(main())
