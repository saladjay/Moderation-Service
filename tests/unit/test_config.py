"""配置管理测试

测试配置加载和验证功能

验证需求：1.4, 8.7
"""

import json
import os
import tempfile
from pathlib import Path

import pytest
import yaml

from moderation_service.utils.config import (
    ModerationConfig,
    PluginConfig,
    PolicyConfig,
    Settings,
    load_config,
    load_config_with_env,
    merge_configs,
    validate_config,
)


class TestPluginConfig:
    """插件配置测试"""

    def test_plugin_config_defaults(self):
        """测试插件配置默认值"""
        config = PluginConfig()
        assert config.enabled is True
        assert config.threshold == 0.6
        assert config.retrieval_threshold == 0.95
        assert config.use_vector_store is True
        assert config.use_cache is True
        assert config.use_third_party is False

    def test_plugin_config_custom_values(self):
        """测试插件配置自定义值"""
        config = PluginConfig(
            enabled=False,
            threshold=0.7,
            retrieval_threshold=0.9,
            use_vector_store=False,
            use_cache=False,
            use_third_party=True,
        )
        assert config.enabled is False
        assert config.threshold == 0.7
        assert config.retrieval_threshold == 0.9
        assert config.use_vector_store is False
        assert config.use_cache is False
        assert config.use_third_party is True

    def test_plugin_config_threshold_validation(self):
        """测试插件配置阈值验证"""
        # 有效阈值
        config = PluginConfig(threshold=0.0)
        assert config.threshold == 0.0

        config = PluginConfig(threshold=1.0)
        assert config.threshold == 1.0

        config = PluginConfig(threshold=0.5)
        assert config.threshold == 0.5

        # 无效阈值
        with pytest.raises(ValueError, match="Threshold must be between"):
            PluginConfig(threshold=-0.1)

        with pytest.raises(ValueError, match="Threshold must be between"):
            PluginConfig(threshold=1.1)

    def test_plugin_config_retrieval_threshold_validation(self):
        """测试插件配置检索阈值验证"""
        # 有效阈值
        config = PluginConfig(retrieval_threshold=0.0)
        assert config.retrieval_threshold == 0.0

        config = PluginConfig(retrieval_threshold=1.0)
        assert config.retrieval_threshold == 1.0

        # 无效阈值
        with pytest.raises(ValueError, match="Threshold must be between"):
            PluginConfig(retrieval_threshold=-0.1)

        with pytest.raises(ValueError, match="Threshold must be between"):
            PluginConfig(retrieval_threshold=1.5)


class TestPolicyConfig:
    """策略配置测试"""

    def test_policy_config_defaults(self):
        """测试策略配置默认值"""
        config = PolicyConfig(name="test")
        assert config.name == "test"
        assert config.description == ""
        assert config.priority_order == ["reject", "rewrite", "warn", "pass"]

    def test_policy_config_custom_values(self):
        """测试策略配置自定义值"""
        config = PolicyConfig(
            name="custom",
            description="Custom policy",
            priority_order=["reject", "warn", "pass", "rewrite"],
        )
        assert config.name == "custom"
        assert config.description == "Custom policy"
        assert config.priority_order == ["reject", "warn", "pass", "rewrite"]

    def test_policy_config_priority_order_validation(self):
        """测试策略配置优先级顺序验证"""
        # 有效优先级顺序
        config = PolicyConfig(
            name="test",
            priority_order=["reject", "rewrite", "warn", "pass"],
        )
        assert len(config.priority_order) == 4

        # 缺少必需标签
        with pytest.raises(ValueError, match="missing required labels"):
            PolicyConfig(
                name="test",
                priority_order=["reject", "rewrite"],
            )

        with pytest.raises(ValueError, match="missing required labels"):
            PolicyConfig(
                name="test",
                priority_order=["reject", "warn", "pass"],
            )

    def test_policy_config_priority_order_extra_labels(self):
        """测试策略配置优先级顺序包含额外标签"""
        # 可以包含额外标签
        config = PolicyConfig(
            name="test",
            priority_order=["reject", "rewrite", "warn", "pass", "custom"],
        )
        assert len(config.priority_order) == 5
        assert "custom" in config.priority_order


class TestModerationConfig:
    """审核配置测试"""

    def test_moderation_config_defaults(self):
        """测试审核配置默认值"""
        config = ModerationConfig()
        assert "intimacy" in config.plugins
        assert config.plugins["intimacy"].enabled is True
        assert "default" in config.policies
        assert config.default_policy == "default"
        assert config.default_dimensions == ["intimacy"]

    def test_moderation_config_custom_plugins(self):
        """测试审核配置自定义插件"""
        config = ModerationConfig(
            plugins={
                "intimacy": PluginConfig(enabled=False),
                "safety": PluginConfig(enabled=True, threshold=0.7),
            }
        )
        assert "intimacy" in config.plugins
        assert config.plugins["intimacy"].enabled is False
        assert "safety" in config.plugins
        assert config.plugins["safety"].enabled is True
        assert config.plugins["safety"].threshold == 0.7

    def test_moderation_config_custom_policies(self):
        """测试审核配置自定义策略"""
        config = ModerationConfig(
            policies={
                "custom": PolicyConfig(
                    name="custom",
                    description="Custom policy",
                    priority_order=["reject", "warn", "pass", "rewrite"],
                )
            }
        )
        assert "custom" in config.policies
        assert config.policies["custom"].name == "custom"
        assert config.policies["custom"].description == "Custom policy"

    def test_moderation_config_default_policy(self):
        """测试审核配置默认策略"""
        config = ModerationConfig(default_policy="strict")
        assert config.default_policy == "strict"

    def test_moderation_config_default_dimensions(self):
        """测试审核配置默认维度"""
        config = ModerationConfig(default_dimensions=["intimacy", "safety"])
        assert config.default_dimensions == ["intimacy", "safety"]


class TestSettings:
    """环境变量配置测试"""

    def test_settings_defaults(self):
        """测试环境变量配置默认值"""
        settings = Settings()
        assert settings.redis_url == "redis://localhost:6379/0"
        assert settings.qdrant_url == "http://localhost:6333"
        assert settings.qdrant_collection_name == "intimacy_samples"
        assert settings.embedding_model == "text-embedding-3-large"
        assert settings.embedding_version == "v2025_01"
        assert settings.active_profile_version == "v2.0"
        assert settings.cache_ttl == 604800
        assert settings.log_level == "INFO"

    def test_settings_log_level_validation(self):
        """测试日志级别验证"""
        # 有效日志级别
        for level in ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]:
            settings = Settings(log_level=level)
            assert settings.log_level == level

        # 小写也应该被接受并转换为大写
        settings = Settings(log_level="debug")
        assert settings.log_level == "DEBUG"

        # 无效日志级别
        with pytest.raises(ValueError, match="Invalid log level"):
            Settings(log_level="INVALID")

    def test_settings_cache_ttl_validation(self):
        """测试缓存 TTL 验证"""
        # 有效 TTL
        settings = Settings(cache_ttl=0)
        assert settings.cache_ttl == 0

        settings = Settings(cache_ttl=3600)
        assert settings.cache_ttl == 3600

        # 无效 TTL
        with pytest.raises(ValueError, match="Cache TTL must be non-negative"):
            Settings(cache_ttl=-1)



class TestLoadConfig:
    """配置加载测试"""

    def test_load_yaml_config(self):
        """测试加载 YAML 配置"""
        yaml_content = """
plugins:
  intimacy:
    enabled: true
    threshold: 0.7
    retrieval_threshold: 0.95
    use_vector_store: true
    use_cache: true
    use_third_party: false

policies:
  default:
    name: default
    description: "Default policy"
    priority_order:
      - reject
      - rewrite
      - warn
      - pass

default_policy: default
default_dimensions:
  - intimacy
"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".yaml", delete=False, encoding="utf-8"
        ) as f:
            f.write(yaml_content)
            temp_path = f.name

        try:
            config = load_config(temp_path)
            assert config.plugins["intimacy"].threshold == 0.7
            assert config.default_policy == "default"
            assert config.default_dimensions == ["intimacy"]
        finally:
            os.unlink(temp_path)

    def test_load_json_config(self):
        """测试加载 JSON 配置"""
        json_content = {
            "plugins": {
                "intimacy": {
                    "enabled": True,
                    "threshold": 0.8,
                    "retrieval_threshold": 0.95,
                    "use_vector_store": True,
                    "use_cache": True,
                    "use_third_party": False,
                }
            },
            "policies": {
                "default": {
                    "name": "default",
                    "description": "Default policy",
                    "priority_order": ["reject", "rewrite", "warn", "pass"],
                }
            },
            "default_policy": "default",
            "default_dimensions": ["intimacy"],
        }

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            json.dump(json_content, f)
            temp_path = f.name

        try:
            config = load_config(temp_path)
            assert config.plugins["intimacy"].threshold == 0.8
            assert config.default_policy == "default"
        finally:
            os.unlink(temp_path)

    def test_load_config_file_not_found(self):
        """测试加载不存在的配置文件"""
        with pytest.raises(FileNotFoundError, match="Configuration file not found"):
            load_config("nonexistent.yaml")

    def test_load_config_unsupported_format(self):
        """测试加载不支持的配置文件格式"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".txt", delete=False, encoding="utf-8"
        ) as f:
            f.write("test")
            temp_path = f.name

        try:
            with pytest.raises(ValueError, match="Unsupported configuration file format"):
                load_config(temp_path)
        finally:
            os.unlink(temp_path)

    def test_load_config_invalid_yaml(self):
        """测试加载无效的 YAML 配置"""
        invalid_yaml = """
plugins:
  intimacy:
    enabled: true
    threshold: [invalid
"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".yaml", delete=False, encoding="utf-8"
        ) as f:
            f.write(invalid_yaml)
            temp_path = f.name

        try:
            with pytest.raises(ValueError, match="Failed to parse YAML file"):
                load_config(temp_path)
        finally:
            os.unlink(temp_path)

    def test_load_config_invalid_json(self):
        """测试加载无效的 JSON 配置"""
        invalid_json = '{"plugins": {"intimacy": {"enabled": true, "threshold": 0.7'

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            f.write(invalid_json)
            temp_path = f.name

        try:
            with pytest.raises(ValueError, match="Failed to parse JSON file"):
                load_config(temp_path)
        finally:
            os.unlink(temp_path)

    def test_load_config_empty_file(self):
        """测试加载空配置文件"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".yaml", delete=False, encoding="utf-8"
        ) as f:
            f.write("")
            temp_path = f.name

        try:
            config = load_config(temp_path)
            # 应该使用默认配置
            assert "intimacy" in config.plugins
            assert "default" in config.policies
        finally:
            os.unlink(temp_path)

    def test_load_config_with_path_object(self):
        """测试使用 Path 对象加载配置"""
        yaml_content = """
plugins:
  intimacy:
    enabled: true
    threshold: 0.6

default_policy: default
default_dimensions:
  - intimacy
"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".yaml", delete=False, encoding="utf-8"
        ) as f:
            f.write(yaml_content)
            temp_path = Path(f.name)

        try:
            config = load_config(temp_path)
            assert config.plugins["intimacy"].threshold == 0.6
        finally:
            os.unlink(temp_path)



class TestValidateConfig:
    """配置验证测试"""

    def test_validate_config_valid(self):
        """测试验证有效配置"""
        config = ModerationConfig()
        # 不应该抛出异常
        validate_config(config)

    def test_validate_config_default_policy_not_found(self):
        """测试验证默认策略不存在"""
        config = ModerationConfig(
            default_policy="nonexistent",
            policies={
                "default": PolicyConfig(name="default"),
            },
        )
        with pytest.raises(ValueError, match="Default policy 'nonexistent' not found"):
            validate_config(config)

    def test_validate_config_default_dimension_not_found(self):
        """测试验证默认维度不存在"""
        config = ModerationConfig(
            default_dimensions=["intimacy", "nonexistent"],
            plugins={
                "intimacy": PluginConfig(),
            },
        )
        with pytest.raises(ValueError, match="Default dimension 'nonexistent' not found"):
            validate_config(config)

    def test_validate_config_default_dimension_disabled(self):
        """测试验证默认维度被禁用"""
        config = ModerationConfig(
            default_dimensions=["intimacy"],
            plugins={
                "intimacy": PluginConfig(enabled=False),
            },
        )
        with pytest.raises(ValueError, match="Default dimension 'intimacy' is disabled"):
            validate_config(config)

    def test_validate_config_retrieval_threshold_less_than_threshold(self):
        """测试验证检索阈值小于审核阈值"""
        config = ModerationConfig(
            plugins={
                "intimacy": PluginConfig(
                    threshold=0.8,
                    retrieval_threshold=0.7,
                ),
            }
        )
        with pytest.raises(
            ValueError,
            match="retrieval_threshold.*should be >= threshold",
        ):
            validate_config(config)

    def test_validate_config_policy_missing_labels(self):
        """测试验证策略缺少必需标签"""
        # 这个测试实际上会在 PolicyConfig 创建时失败
        # 但我们仍然测试 validate_config 的逻辑
        config = ModerationConfig(
            policies={
                "test": PolicyConfig(
                    name="test",
                    priority_order=["reject", "rewrite", "warn", "pass"],
                ),
            }
        )
        # 应该通过验证
        validate_config(config)

    def test_validate_config_multiple_errors(self):
        """测试验证多个错误"""
        config = ModerationConfig(
            default_policy="nonexistent",
            default_dimensions=["intimacy", "missing"],
            plugins={
                "intimacy": PluginConfig(
                    threshold=0.9,
                    retrieval_threshold=0.8,
                ),
            },
            policies={
                "default": PolicyConfig(name="default"),
            },
        )
        with pytest.raises(ValueError) as exc_info:
            validate_config(config)

        error_msg = str(exc_info.value)
        assert "Default policy 'nonexistent' not found" in error_msg
        assert "Default dimension 'missing' not found" in error_msg
        assert "retrieval_threshold" in error_msg


class TestMergeConfigs:
    """配置合并测试"""

    def test_merge_configs_simple(self):
        """测试简单配置合并"""
        base = ModerationConfig(default_policy="default")
        override = {"default_policy": "strict"}

        merged = merge_configs(base, override)
        assert merged.default_policy == "strict"

    def test_merge_configs_nested(self):
        """测试嵌套配置合并"""
        base = ModerationConfig(
            plugins={
                "intimacy": PluginConfig(threshold=0.6),
            }
        )
        override = {
            "plugins": {
                "intimacy": {
                    "threshold": 0.8,
                }
            }
        }

        merged = merge_configs(base, override)
        assert merged.plugins["intimacy"].threshold == 0.8

    def test_merge_configs_add_new_plugin(self):
        """测试合并时添加新插件"""
        base = ModerationConfig(
            plugins={
                "intimacy": PluginConfig(),
            }
        )
        override = {
            "plugins": {
                "safety": {
                    "enabled": True,
                    "threshold": 0.7,
                }
            }
        }

        merged = merge_configs(base, override)
        assert "intimacy" in merged.plugins
        assert "safety" in merged.plugins
        assert merged.plugins["safety"].threshold == 0.7

    def test_merge_configs_preserve_base(self):
        """测试合并时保留基础配置"""
        base = ModerationConfig(
            default_policy="default",
            default_dimensions=["intimacy"],
        )
        override = {"default_policy": "strict"}

        merged = merge_configs(base, override)
        assert merged.default_policy == "strict"
        assert merged.default_dimensions == ["intimacy"]

        # 原始配置不应该被修改
        assert base.default_policy == "default"


class TestLoadConfigWithEnv:
    """环境变量配置加载测试"""

    def test_load_config_with_env_no_file(self):
        """测试只使用环境变量加载配置"""
        settings, moderation_config = load_config_with_env()

        assert isinstance(settings, Settings)
        assert isinstance(moderation_config, ModerationConfig)
        assert "intimacy" in moderation_config.plugins

    def test_load_config_with_env_with_file(self):
        """测试使用配置文件加载配置"""
        yaml_content = """
plugins:
  intimacy:
    enabled: true
    threshold: 0.75

default_policy: default
default_dimensions:
  - intimacy
"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".yaml", delete=False, encoding="utf-8"
        ) as f:
            f.write(yaml_content)
            temp_path = f.name

        try:
            settings, moderation_config = load_config_with_env(temp_path)

            assert isinstance(settings, Settings)
            assert isinstance(moderation_config, ModerationConfig)
            assert moderation_config.plugins["intimacy"].threshold == 0.75
        finally:
            os.unlink(temp_path)

    def test_load_config_with_env_invalid_file(self):
        """测试使用无效配置文件加载配置"""
        with pytest.raises(FileNotFoundError):
            load_config_with_env("nonexistent.yaml")



class TestConfigurationIntegration:
    """配置集成测试"""

    def test_full_yaml_config_loading(self):
        """测试完整 YAML 配置加载"""
        yaml_content = """
plugins:
  intimacy:
    enabled: true
    threshold: 0.7
    retrieval_threshold: 0.95
    use_vector_store: true
    use_cache: true
    use_third_party: false
  safety:
    enabled: false
    threshold: 0.8
    retrieval_threshold: 0.95
    use_vector_store: true
    use_cache: true
    use_third_party: false

policies:
  default:
    name: default
    description: "Default policy"
    priority_order:
      - reject
      - rewrite
      - warn
      - pass
  strict:
    name: strict
    description: "Strict policy"
    priority_order:
      - reject
      - rewrite
      - warn
      - pass
  permissive:
    name: permissive
    description: "Permissive policy"
    priority_order:
      - reject
      - warn
      - pass
      - rewrite

default_policy: default
default_dimensions:
  - intimacy
"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".yaml", delete=False, encoding="utf-8"
        ) as f:
            f.write(yaml_content)
            temp_path = f.name

        try:
            config = load_config(temp_path)
            validate_config(config)

            # 验证插件配置
            assert len(config.plugins) == 2
            assert config.plugins["intimacy"].enabled is True
            assert config.plugins["intimacy"].threshold == 0.7
            assert config.plugins["safety"].enabled is False
            assert config.plugins["safety"].threshold == 0.8

            # 验证策略配置
            assert len(config.policies) == 3
            assert config.policies["default"].name == "default"
            assert config.policies["strict"].name == "strict"
            assert config.policies["permissive"].name == "permissive"

            # 验证默认设置
            assert config.default_policy == "default"
            assert config.default_dimensions == ["intimacy"]
        finally:
            os.unlink(temp_path)

    def test_full_json_config_loading(self):
        """测试完整 JSON 配置加载"""
        json_content = {
            "plugins": {
                "intimacy": {
                    "enabled": True,
                    "threshold": 0.65,
                    "retrieval_threshold": 0.95,
                    "use_vector_store": True,
                    "use_cache": True,
                    "use_third_party": False,
                }
            },
            "policies": {
                "default": {
                    "name": "default",
                    "description": "Default policy",
                    "priority_order": ["reject", "rewrite", "warn", "pass"],
                },
                "custom": {
                    "name": "custom",
                    "description": "Custom policy",
                    "priority_order": ["reject", "warn", "rewrite", "pass"],
                },
            },
            "default_policy": "default",
            "default_dimensions": ["intimacy"],
        }

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            json.dump(json_content, f)
            temp_path = f.name

        try:
            config = load_config(temp_path)
            validate_config(config)

            assert config.plugins["intimacy"].threshold == 0.65
            assert len(config.policies) == 2
            assert "custom" in config.policies
        finally:
            os.unlink(temp_path)

    def test_config_validation_workflow(self):
        """测试配置验证工作流"""
        # 1. 创建配置
        config = ModerationConfig(
            plugins={
                "intimacy": PluginConfig(threshold=0.7),
                "safety": PluginConfig(enabled=False),
            },
            policies={
                "default": PolicyConfig(name="default"),
                "strict": PolicyConfig(name="strict"),
            },
            default_policy="default",
            default_dimensions=["intimacy"],
        )

        # 2. 验证配置
        validate_config(config)

        # 3. 修改配置
        override = {
            "default_policy": "strict",
            "plugins": {
                "intimacy": {
                    "threshold": 0.8,
                }
            },
        }

        # 4. 合并配置
        merged = merge_configs(config, override)

        # 5. 再次验证
        validate_config(merged)

        assert merged.default_policy == "strict"
        assert merged.plugins["intimacy"].threshold == 0.8


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
