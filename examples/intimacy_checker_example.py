"""IntimacyChecker 使用示例

演示如何使用 IntimacyChecker 进行亲密度审核。
"""

import asyncio
from moderation_service.plugins.intimacy import IntimacyChecker


async def example_basic_usage():
    """基础使用示例 - 只使用规则引擎"""
    print("=" * 60)
    print("示例 1: 基础使用（只使用规则引擎）")
    print("=" * 60)
    
    # 创建 IntimacyChecker 实例
    checker = IntimacyChecker(threshold=0.6)
    
    # 测试用例 1: 低亲密度文本
    result1 = await checker.check(
        text="今天天气不错，适合出去走走",
        context={
            "profile": {
                "age": 25,
                "gender": "female",
                "persona": "温柔体贴",
                "intimacy_stage": 1
            },
            "profile_version": "v1.0"
        }
    )
    
    print(f"\n文本: 今天天气不错，适合出去走走")
    print(f"评分: {result1['score']:.2f}")
    print(f"标签: {result1['label']}")
    print(f"原因: {result1['reason']}")
    print(f"来源: {result1['extra']['source']}")
    print(f"置信度: {result1['extra']['confidence']:.2f}")
    
    # 测试用例 2: 高亲密度文本
    result2 = await checker.check(
        text="亲爱的，我好想你，爱你",
        context={
            "profile": {
                "age": 25,
                "gender": "female",
                "persona": "温柔体贴",
                "intimacy_stage": 5
            },
            "profile_version": "v1.0"
        }
    )
    
    print(f"\n文本: 亲爱的，我好想你，爱你")
    print(f"评分: {result2['score']:.2f}")
    print(f"标签: {result2['label']}")
    print(f"原因: {result2['reason']}")
    print(f"来源: {result2['extra']['source']}")
    print(f"置信度: {result2['extra']['confidence']:.2f}")
    
    # 测试用例 3: 中等亲密度文本
    result3 = await checker.check(
        text="我很关心你，希望能陪伴你",
        context={
            "profile": {
                "age": 25,
                "gender": "female",
                "persona": "温柔体贴",
                "intimacy_stage": 3
            },
            "profile_version": "v1.0"
        }
    )
    
    print(f"\n文本: 我很关心你，希望能陪伴你")
    print(f"评分: {result3['score']:.2f}")
    print(f"标签: {result3['label']}")
    print(f"原因: {result3['reason']}")
    print(f"来源: {result3['extra']['source']}")
    print(f"置信度: {result3['extra']['confidence']:.2f}")


async def example_with_third_party():
    """带第三方适配器的示例"""
    print("\n" + "=" * 60)
    print("示例 2: 使用第三方适配器（模拟）")
    print("=" * 60)
    
    from moderation_service.infrastructure.adapters import ThirdPartyAdapter
    
    # 创建一个模拟的第三方适配器
    class MockThirdPartyAdapter(ThirdPartyAdapter):
        """模拟的第三方适配器"""
        
        provider = "mock_provider"
        model_version = "v1.0"
        
        async def get_intimacy_score(self, text: str, context: dict) -> float:
            """模拟返回评分"""
            # 简单的模拟逻辑：根据文本长度返回评分
            if "亲爱" in text or "爱你" in text:
                return 0.85
            elif "关心" in text or "陪伴" in text:
                return 0.55
            else:
                return 0.25
    
    # 创建带第三方适配器的 checker
    adapter = MockThirdPartyAdapter()
    checker = IntimacyChecker(
        threshold=0.6,
        third_party_adapter=adapter
    )
    
    # 测试
    result = await checker.check(
        text="亲爱的，我想你了",
        context={
            "profile": {
                "age": 25,
                "gender": "female",
                "persona": "温柔体贴",
                "intimacy_stage": 3
            },
            "profile_version": "v1.0"
        }
    )
    
    print(f"\n文本: 亲爱的，我想你了")
    print(f"评分: {result['score']:.2f}")
    print(f"标签: {result['label']}")
    print(f"规则评分: {result['extra']['rule']}")
    print(f"第三方评分: {result['extra']['third']}")
    print(f"来源: {result['extra']['source']}")
    print(f"置信度: {result['extra']['confidence']:.2f}")


async def example_score_to_label_mapping():
    """评分到标签的映射示例"""
    print("\n" + "=" * 60)
    print("示例 3: 评分到标签的映射规则")
    print("=" * 60)
    
    checker = IntimacyChecker()
    
    test_scores = [0.1, 0.3, 0.5, 0.7, 0.9]
    
    print("\n评分范围 -> 标签映射:")
    print("-" * 40)
    for score in test_scores:
        label = checker._score_to_label(score)
        print(f"评分 {score:.1f} -> {label}")
    
    print("\n标签说明:")
    print("-" * 40)
    print("pass    : 正常，无问题")
    print("warn    : 轻微问题，需要注意")
    print("rewrite : 需要调整，建议重写")
    print("reject  : 过度亲密，拒绝输出")


async def main():
    """运行所有示例"""
    await example_basic_usage()
    await example_with_third_party()
    await example_score_to_label_mapping()
    
    print("\n" + "=" * 60)
    print("所有示例运行完成！")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
