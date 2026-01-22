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
    def test_plugin_config_defaults(self):
        config = PluginConfig()
        assert config.enabled is True
        assert config.threshold == 0.6


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
