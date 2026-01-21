"""维度路由器使用示例"""

import asyncio
from moderation_service.core.router import (
    build_plugins,
    register_plugin,
    get_available_dimensions,
    PLUGIN_REGISTRY,
)
from moderation_service.plugins.base import ModerationPlugin


async def example_basic_usage():
    """基础使用示例"""
    print("=== 基础使用示例 ===\n")
    
    # 1. 查看所有可用的审核维度
    dimensions = get_available_dimensions()
    print(f"可用的审核维度: {dimensions}\n")
    
    # 2. 构建所有插件（使用默认配置）
    all_plugins = build_plugins()
    print(f"构建了 {len(all_plugins)} 个插件:")
    for plugin in all_plugins:
        print(f"  - {plugin.name}")
    print()
    
    # 3. 只构建特定维度的插件
    intimacy_plugins = build_plugins(dimensions=["intimacy"])
    print(f"只构建亲密度插件: {intimacy_plugins[0].name}\n")


async def example_with_config():
    """使用配置构建插件"""
    print("=== 使用配置构建插件 ===\n")
    
    # 准备配置
    config = {
        "intimacy": {
            "threshold": 0.7,  # 自定义阈值
            "retrieval_threshold": 0.98,  # 自定义检索阈值
        }
    }
    
    # 构建插件
    plugins = build_plugins(dimensions=["intimacy"], config=config)
    plugin = plugins[0]
    
    print(f"插件名称: {plugin.name}")
    print(f"阈值: {plugin.threshold}")
    print(f"检索阈值: {plugin.retrieval_threshold}\n")


async def example_custom_plugin():
    """注册和使用自定义插件"""
    print("=== 注册自定义插件 ===\n")
    
    # 定义自定义插件
    class CustomChecker(ModerationPlugin):
        """自定义审核插件示例"""
        
        name = "custom"
        
        def __init__(self, custom_param: str = "default"):
            self.custom_param = custom_param
        
        async def check(self, text: str, context: dict) -> dict:
            """简单的自定义审核逻辑"""
            score = 0.5
            if "特殊关键词" in text:
                score = 0.9
            
            return {
                "score": score,
                "label": "pass" if score < 0.6 else "warn",
                "reason": f"custom check with param={self.custom_param}",
                "extra": {"custom_param": self.custom_param}
            }
    
    # 注册自定义插件
    register_plugin("custom", CustomChecker)
    print(f"注册后的可用维度: {get_available_dimensions()}\n")
    
    # 使用自定义插件
    config = {
        "custom": {
            "custom_param": "my_value"
        }
    }
    plugins = build_plugins(dimensions=["custom"], config=config)
    plugin = plugins[0]
    
    # 测试自定义插件
    result = await plugin.check("测试文本", {})
    print(f"自定义插件审核结果:")
    print(f"  score: {result['score']}")
    print(f"  label: {result['label']}")
    print(f"  reason: {result['reason']}\n")
    
    # 清理（实际使用中不需要）
    if "custom" in PLUGIN_REGISTRY:
        del PLUGIN_REGISTRY["custom"]


async def example_error_handling():
    """错误处理示例"""
    print("=== 错误处理示例 ===\n")
    
    # 尝试构建不存在的维度
    try:
        build_plugins(dimensions=["nonexistent"])
    except ValueError as e:
        print(f"捕获到预期的错误: {e}\n")
    
    # 尝试注册非插件类
    try:
        class NotAPlugin:
            pass
        register_plugin("invalid", NotAPlugin)
    except TypeError as e:
        print(f"捕获到预期的错误: {e}\n")


async def example_multiple_plugins():
    """使用多个插件"""
    print("=== 使用多个插件 ===\n")
    
    # 注册一个测试插件
    class TestChecker(ModerationPlugin):
        name = "test"
        
        async def check(self, text: str, context: dict) -> dict:
            return {
                "score": 0.3,
                "label": "pass",
                "reason": "test check",
                "extra": {}
            }
    
    register_plugin("test", TestChecker)
    
    try:
        # 构建多个插件
        config = {
            "intimacy": {"threshold": 0.6},
            "test": {},
        }
        plugins = build_plugins(
            dimensions=["intimacy", "test"],
            config=config
        )
        
        print(f"构建了 {len(plugins)} 个插件:")
        for plugin in plugins:
            print(f"  - {plugin.name}")
        
        # 依次执行所有插件
        text = "测试文本"
        context = {"profile": {"age": 25, "gender": "female"}}
        
        print(f"\n对文本 '{text}' 执行审核:")
        for plugin in plugins:
            result = await plugin.check(text, context)
            print(f"  {plugin.name}: score={result['score']:.2f}, label={result['label']}")
        print()
    finally:
        # 清理
        if "test" in PLUGIN_REGISTRY:
            del PLUGIN_REGISTRY["test"]


async def main():
    """运行所有示例"""
    await example_basic_usage()
    await example_with_config()
    await example_custom_plugin()
    await example_error_handling()
    await example_multiple_plugins()
    
    print("=== 所有示例完成 ===")


if __name__ == "__main__":
    asyncio.run(main())
