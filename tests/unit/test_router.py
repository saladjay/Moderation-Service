"""测试维度路由器"""

import pytest
from typing import Any

from moderation_service.core.router import (
    PLUGIN_REGISTRY,
    build_plugins,
    register_plugin,
    get_available_dimensions,
)
from moderation_service.plugins.base import ModerationPlugin
from moderation_service.plugins.intimacy import IntimacyChecker


class MockPlugin(ModerationPlugin):
    """用于测试的模拟插件"""
    
    name = "mock"
    
    def __init__(self, test_param: str = "default"):
        self.test_param = test_param
    
    async def check(self, text: str, context: dict[str, Any]) -> dict[str, Any]:
        return {
            "score": 0.5,
            "label": "pass",
            "reason": "mock",
            "extra": {"test_param": self.test_param}
        }


class TestPluginRegistry:
    """测试插件注册表"""
    
    def test_registry_contains_intimacy(self):
        """测试注册表包含亲密度插件"""
        assert "intimacy" in PLUGIN_REGISTRY
        assert PLUGIN_REGISTRY["intimacy"] == IntimacyChecker
    
    def test_registry_is_dict(self):
        """测试注册表是字典类型"""
        assert isinstance(PLUGIN_REGISTRY, dict)
    
    def test_registry_values_are_plugin_classes(self):
        """测试注册表的值都是插件类"""
        for dimension, plugin_class in PLUGIN_REGISTRY.items():
            assert issubclass(plugin_class, ModerationPlugin)


class TestBuildPlugins:
    """测试 build_plugins 函数"""
    
    def test_build_all_plugins_when_no_dimensions_specified(self):
        """测试未指定维度时构建所有插件"""
        plugins = build_plugins()
        
        # 应该返回所有已注册的插件
        assert len(plugins) == len(PLUGIN_REGISTRY)
        
        # 验证每个插件都是 ModerationPlugin 的实例
        for plugin in plugins:
            assert isinstance(plugin, ModerationPlugin)
    
    def test_build_specific_plugin(self):
        """测试构建特定插件"""
        plugins = build_plugins(dimensions=["intimacy"])
        
        assert len(plugins) == 1
        assert isinstance(plugins[0], IntimacyChecker)
        assert plugins[0].name == "intimacy"
    
    def test_build_plugin_with_config(self):
        """测试使用配置构建插件"""
        config = {
            "intimacy": {
                "threshold": 0.7,
                "retrieval_threshold": 0.98,
            }
        }
        
        plugins = build_plugins(dimensions=["intimacy"], config=config)
        
        assert len(plugins) == 1
        plugin = plugins[0]
        assert plugin.threshold == 0.7
        assert plugin.retrieval_threshold == 0.98
    
    def test_build_plugin_without_config_uses_defaults(self):
        """测试不提供配置时使用默认参数"""
        plugins = build_plugins(dimensions=["intimacy"])
        
        assert len(plugins) == 1
        plugin = plugins[0]
        # 验证使用了默认值
        assert plugin.threshold == 0.6
        assert plugin.retrieval_threshold == 0.95
    
    def test_build_unknown_dimension_raises_error(self):
        """测试构建未知维度时抛出错误"""
        with pytest.raises(ValueError) as exc_info:
            build_plugins(dimensions=["unknown_dimension"])
        
        assert "Unknown dimensions" in str(exc_info.value)
        assert "unknown_dimension" in str(exc_info.value)
    
    def test_build_multiple_unknown_dimensions_raises_error(self):
        """测试构建多个未知维度时抛出错误"""
        with pytest.raises(ValueError) as exc_info:
            build_plugins(dimensions=["unknown1", "unknown2"])
        
        error_msg = str(exc_info.value)
        assert "Unknown dimensions" in error_msg
        assert "unknown1" in error_msg
        assert "unknown2" in error_msg
    
    def test_build_mixed_known_and_unknown_dimensions_raises_error(self):
        """测试混合已知和未知维度时抛出错误"""
        with pytest.raises(ValueError) as exc_info:
            build_plugins(dimensions=["intimacy", "unknown"])
        
        error_msg = str(exc_info.value)
        assert "Unknown dimensions" in error_msg
        assert "unknown" in error_msg
    
    def test_build_empty_dimensions_list(self):
        """测试空维度列表返回空插件列表"""
        plugins = build_plugins(dimensions=[])
        assert len(plugins) == 0
    
    def test_build_plugins_preserves_order(self):
        """测试构建插件时保持顺序"""
        # 先注册一个测试插件
        register_plugin("test_plugin", MockPlugin)
        
        try:
            dimensions = ["intimacy", "test_plugin"]
            plugins = build_plugins(dimensions=dimensions)
            
            assert len(plugins) == 2
            assert plugins[0].name == "intimacy"
            assert plugins[1].name == "mock"
        finally:
            # 清理测试插件
            if "test_plugin" in PLUGIN_REGISTRY:
                del PLUGIN_REGISTRY["test_plugin"]


class TestRegisterPlugin:
    """测试 register_plugin 函数"""
    
    def test_register_new_plugin(self):
        """测试注册新插件"""
        # 确保测试前插件不存在
        if "test_new" in PLUGIN_REGISTRY:
            del PLUGIN_REGISTRY["test_new"]
        
        register_plugin("test_new", MockPlugin)
        
        try:
            assert "test_new" in PLUGIN_REGISTRY
            assert PLUGIN_REGISTRY["test_new"] == MockPlugin
        finally:
            # 清理
            del PLUGIN_REGISTRY["test_new"]
    
    def test_register_plugin_overwrites_existing(self):
        """测试注册已存在的维度会覆盖"""
        # 先注册一个插件
        register_plugin("test_overwrite", MockPlugin)
        
        try:
            # 再次注册相同维度
            class AnotherMockPlugin(ModerationPlugin):
                name = "another"
                async def check(self, text, context):
                    return {"score": 0, "label": "pass", "reason": "", "extra": {}}
            
            register_plugin("test_overwrite", AnotherMockPlugin)
            
            # 验证已被覆盖
            assert PLUGIN_REGISTRY["test_overwrite"] == AnotherMockPlugin
        finally:
            # 清理
            if "test_overwrite" in PLUGIN_REGISTRY:
                del PLUGIN_REGISTRY["test_overwrite"]
    
    def test_register_non_plugin_class_raises_error(self):
        """测试注册非插件类时抛出错误"""
        class NotAPlugin:
            pass
        
        with pytest.raises(TypeError) as exc_info:
            register_plugin("invalid", NotAPlugin)
        
        assert "must inherit from ModerationPlugin" in str(exc_info.value)
    
    def test_register_plugin_can_be_used_in_build(self):
        """测试注册的插件可以被 build_plugins 使用"""
        register_plugin("test_build", MockPlugin)
        
        try:
            plugins = build_plugins(dimensions=["test_build"])
            
            assert len(plugins) == 1
            assert isinstance(plugins[0], MockPlugin)
            assert plugins[0].name == "mock"
        finally:
            # 清理
            del PLUGIN_REGISTRY["test_build"]


class TestGetAvailableDimensions:
    """测试 get_available_dimensions 函数"""
    
    def test_returns_list_of_dimensions(self):
        """测试返回维度列表"""
        dimensions = get_available_dimensions()
        
        assert isinstance(dimensions, list)
        assert len(dimensions) > 0
    
    def test_contains_intimacy(self):
        """测试包含亲密度维度"""
        dimensions = get_available_dimensions()
        assert "intimacy" in dimensions
    
    def test_reflects_registry_changes(self):
        """测试反映注册表的变化"""
        # 记录初始维度数量
        initial_count = len(get_available_dimensions())
        
        # 注册新插件
        register_plugin("test_available", MockPlugin)
        
        try:
            # 验证维度列表增加了
            dimensions = get_available_dimensions()
            assert len(dimensions) == initial_count + 1
            assert "test_available" in dimensions
        finally:
            # 清理
            del PLUGIN_REGISTRY["test_available"]
            
            # 验证维度列表恢复
            dimensions = get_available_dimensions()
            assert len(dimensions) == initial_count


class TestPluginEnableDisable:
    """测试插件启用/禁用功能 - 需求 1.4"""
    
    def test_enable_single_dimension(self):
        """测试启用单个维度"""
        plugins = build_plugins(dimensions=["intimacy"])
        
        assert len(plugins) == 1
        assert plugins[0].name == "intimacy"
    
    def test_disable_all_dimensions(self):
        """测试禁用所有维度（空列表）"""
        plugins = build_plugins(dimensions=[])
        
        assert len(plugins) == 0
    
    def test_enable_multiple_dimensions(self):
        """测试启用多个维度"""
        # 注册额外的测试插件
        register_plugin("test_dim1", MockPlugin)
        register_plugin("test_dim2", MockPlugin)
        
        try:
            plugins = build_plugins(dimensions=["intimacy", "test_dim1", "test_dim2"])
            
            assert len(plugins) == 3
            plugin_names = [p.name for p in plugins]
            assert "intimacy" in plugin_names
            assert "mock" in plugin_names  # MockPlugin 的 name 是 "mock"
        finally:
            # 清理
            if "test_dim1" in PLUGIN_REGISTRY:
                del PLUGIN_REGISTRY["test_dim1"]
            if "test_dim2" in PLUGIN_REGISTRY:
                del PLUGIN_REGISTRY["test_dim2"]
    
    def test_selective_enable_from_multiple_available(self):
        """测试从多个可用维度中选择性启用"""
        # 注册额外的测试插件
        register_plugin("test_optional1", MockPlugin)
        register_plugin("test_optional2", MockPlugin)
        
        try:
            # 只启用其中一个
            plugins = build_plugins(dimensions=["intimacy"])
            
            # 验证只有指定的维度被启用
            assert len(plugins) == 1
            assert plugins[0].name == "intimacy"
            
            # 验证其他维度未被启用
            plugin_names = [p.name for p in plugins]
            assert "test_optional1" not in [p.name for p in plugins]
        finally:
            # 清理
            if "test_optional1" in PLUGIN_REGISTRY:
                del PLUGIN_REGISTRY["test_optional1"]
            if "test_optional2" in PLUGIN_REGISTRY:
                del PLUGIN_REGISTRY["test_optional2"]
    
    def test_enable_all_when_none_specified(self):
        """测试未指定维度时启用所有已注册插件"""
        # 记录当前注册的维度数量
        initial_dimensions = list(PLUGIN_REGISTRY.keys())
        
        plugins = build_plugins(dimensions=None)
        
        # 验证所有维度都被启用
        assert len(plugins) == len(initial_dimensions)
    
    def test_enable_disable_does_not_affect_registry(self):
        """测试启用/禁用不影响注册表本身"""
        initial_registry = dict(PLUGIN_REGISTRY)
        
        # 启用部分维度
        build_plugins(dimensions=["intimacy"])
        
        # 验证注册表未被修改
        assert PLUGIN_REGISTRY == initial_registry
        
        # 禁用所有维度
        build_plugins(dimensions=[])
        
        # 验证注册表仍未被修改
        assert PLUGIN_REGISTRY == initial_registry


class TestUnknownDimensionHandling:
    """测试未知维度处理 - 需求 1.4"""
    
    def test_unknown_dimension_raises_value_error(self):
        """测试未知维度抛出 ValueError"""
        with pytest.raises(ValueError) as exc_info:
            build_plugins(dimensions=["nonexistent"])
        
        error_msg = str(exc_info.value)
        assert "Unknown dimensions" in error_msg
        assert "nonexistent" in error_msg
    
    def test_unknown_dimension_error_lists_available(self):
        """测试错误消息包含可用维度列表"""
        with pytest.raises(ValueError) as exc_info:
            build_plugins(dimensions=["invalid_dimension"])
        
        error_msg = str(exc_info.value)
        assert "Available dimensions" in error_msg
        # 应该列出至少包含 intimacy
        assert "intimacy" in error_msg
    
    def test_multiple_unknown_dimensions_all_listed(self):
        """测试多个未知维度都被列出"""
        unknown = ["unknown1", "unknown2", "unknown3"]
        
        with pytest.raises(ValueError) as exc_info:
            build_plugins(dimensions=unknown)
        
        error_msg = str(exc_info.value)
        for dim in unknown:
            assert dim in error_msg
    
    def test_partial_unknown_dimensions_raises_error(self):
        """测试部分未知维度也会抛出错误"""
        with pytest.raises(ValueError) as exc_info:
            build_plugins(dimensions=["intimacy", "unknown_dim"])
        
        error_msg = str(exc_info.value)
        assert "Unknown dimensions" in error_msg
        assert "unknown_dim" in error_msg
        # 已知维度不应该在错误消息中
        assert error_msg.count("intimacy") <= 1  # 可能在 "Available" 列表中
    
    def test_unknown_dimension_does_not_create_plugin(self):
        """测试未知维度不会创建任何插件"""
        try:
            build_plugins(dimensions=["unknown"])
        except ValueError:
            pass  # 预期会抛出错误
        
        # 验证没有创建插件实例
        # 通过再次调用已知维度来验证系统状态正常
        plugins = build_plugins(dimensions=["intimacy"])
        assert len(plugins) == 1
    
    def test_case_sensitive_dimension_names(self):
        """测试维度名称大小写敏感"""
        # "intimacy" 存在，但 "Intimacy" 不存在
        with pytest.raises(ValueError) as exc_info:
            build_plugins(dimensions=["Intimacy"])
        
        assert "Unknown dimensions" in str(exc_info.value)
    
    def test_empty_string_dimension_is_unknown(self):
        """测试空字符串维度被视为未知"""
        with pytest.raises(ValueError) as exc_info:
            build_plugins(dimensions=[""])
        
        assert "Unknown dimensions" in str(exc_info.value)
    
    def test_whitespace_dimension_is_unknown(self):
        """测试空白字符维度被视为未知"""
        with pytest.raises(ValueError) as exc_info:
            build_plugins(dimensions=["  "])
        
        assert "Unknown dimensions" in str(exc_info.value)


class TestRouterIntegration:
    """测试路由器集成场景"""
    
    def test_build_and_use_plugin(self):
        """测试构建并使用插件"""
        plugins = build_plugins(dimensions=["intimacy"])
        
        assert len(plugins) == 1
        plugin = plugins[0]
        
        # 验证插件可以正常调用
        assert hasattr(plugin, "check")
        assert callable(plugin.check)
    
    def test_build_with_partial_config(self):
        """测试部分配置"""
        config = {
            "intimacy": {
                "threshold": 0.8,
                # 其他参数使用默认值
            }
        }
        
        plugins = build_plugins(dimensions=["intimacy"], config=config)
        plugin = plugins[0]
        
        # 验证配置的参数
        assert plugin.threshold == 0.8
        # 验证未配置的参数使用默认值
        assert plugin.retrieval_threshold == 0.95
    
    def test_build_multiple_plugins_with_different_configs(self):
        """测试构建多个插件并使用不同配置"""
        # 注册测试插件
        register_plugin("test_multi", MockPlugin)
        
        try:
            config = {
                "intimacy": {"threshold": 0.7},
                "test_multi": {"test_param": "custom_value"},
            }
            
            plugins = build_plugins(
                dimensions=["intimacy", "test_multi"],
                config=config
            )
            
            assert len(plugins) == 2
            
            # 验证第一个插件
            intimacy_plugin = plugins[0]
            assert isinstance(intimacy_plugin, IntimacyChecker)
            assert intimacy_plugin.threshold == 0.7
            
            # 验证第二个插件
            test_plugin = plugins[1]
            assert isinstance(test_plugin, MockPlugin)
            assert test_plugin.test_param == "custom_value"
        finally:
            # 清理
            if "test_multi" in PLUGIN_REGISTRY:
                del PLUGIN_REGISTRY["test_multi"]
