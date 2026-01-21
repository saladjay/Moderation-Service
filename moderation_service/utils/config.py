"""配置管理模块

实现需求：
- 1.4: 支持通过配置启用或禁用特定审核插件
- 8.7: 支持通过配置文件定义不同的策略规则

支持的配置源（按优先级从高到低）：
1. 环境变量
2. YAML/JSON 配置文件
3. 默认值

Examples:
    >>> # 从环境变量加载
    >>> settings = Settings()
    
    >>> # 从 YAML 文件加载
    >>> config = load_config("config.yaml")
    
    >>> # 从 JSON 文件加载
    >>> config = load_config("config.json")
    
    >>> # 验证配置
    >>> validate_config(config)
"""

import json
import logging
import os
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)


class PluginConfig(BaseModel):
    """插件配置模型"""

    enabled: bool = Field(default=True, description="是否启用该插件")
    threshold: float = Field(default=0.6, ge=0.0, le=1.0, description="审核阈值")
    retrieval_threshold: float = Field(
        default=0.95, ge=0.0, le=1.0, description="向量检索相似度阈值"
    )
    use_vector_store: bool = Field(default=True, description="是否使用向量存储")
    use_cache: bool = Field(default=True, description="是否使用缓存")
    use_third_party: bool = Field(default=False, description="是否使用第三方 API")

    @field_validator("threshold", "retrieval_threshold")
    @classmethod
    def validate_threshold(cls, v: float) -> float:
        """验证阈值在 0-1 之间"""
        if not 0.0 <= v <= 1.0:
            raise ValueError(f"Threshold must be between 0.0 and 1.0, got {v}")
        return v


class PolicyConfig(BaseModel):
    """策略配置模型"""

    name: str = Field(description="策略名称")
    description: str = Field(default="", description="策略描述")
    priority_order: list[str] = Field(
        default=["reject", "rewrite", "warn", "pass"],
        description="决策优先级顺序",
    )

    @field_validator("priority_order")
    @classmethod
    def validate_priority_order(cls, v: list[str]) -> list[str]:
        """验证优先级顺序包含所有必需的标签"""
        required_labels = {"reject", "rewrite", "warn", "pass"}
        provided_labels = set(v)
        if not required_labels.issubset(provided_labels):
            missing = required_labels - provided_labels
            raise ValueError(f"Priority order missing required labels: {missing}")
        return v


class ModerationConfig(BaseModel):
    """审核服务配置模型"""

    # 插件配置
    plugins: dict[str, PluginConfig] = Field(
        default_factory=lambda: {
            "intimacy": PluginConfig(),
        },
        description="插件配置字典",
    )

    # 策略配置
    policies: dict[str, PolicyConfig] = Field(
        default_factory=lambda: {
            "default": PolicyConfig(
                name="default",
                description="默认策略",
                priority_order=["reject", "rewrite", "warn", "pass"],
            ),
            "strict": PolicyConfig(
                name="strict",
                description="严格策略",
                priority_order=["reject", "rewrite", "warn", "pass"],
            ),
            "permissive": PolicyConfig(
                name="permissive",
                description="宽松策略",
                priority_order=["reject", "warn", "pass", "rewrite"],
            ),
        },
        description="策略配置字典",
    )

    # 默认设置
    default_policy: str = Field(default="default", description="默认策略名称")
    default_dimensions: list[str] = Field(
        default=["intimacy"], description="默认审核维度"
    )

    @field_validator("default_policy")
    @classmethod
    def validate_default_policy(cls, v: str, info) -> str:
        """验证默认策略存在"""
        # Note: 在实例化时，policies 字段可能还未设置
        # 所以这里只做基本验证，完整验证在 validate_config 中进行
        return v


class Settings(BaseSettings):
    """应用配置

    支持从环境变量和 .env 文件加载配置。
    环境变量优先级高于 .env 文件。

    Examples:
        >>> # 从环境变量加载
        >>> settings = Settings()
        >>> print(settings.redis_url)

        >>> # 从自定义 .env 文件加载
        >>> settings = Settings(_env_file="custom.env")
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        env_prefix="MODERATION_",
    )

    # Redis Configuration
    redis_url: str = Field(default="redis://localhost:6379/0")

    # Qdrant Configuration
    qdrant_url: str = Field(default="http://localhost:6333")
    qdrant_api_key: str | None = Field(default=None)
    qdrant_collection_name: str = Field(default="intimacy_samples")

    # PostgreSQL Configuration
    database_url: str = Field(
        default="postgresql://user:password@localhost:5432/moderation"
    )

    # Embedding Configuration
    embedding_model: str = Field(default="text-embedding-3-large")
    embedding_version: str = Field(default="v2025_01")
    active_profile_version: str = Field(default="v2.0")

    # Cache Configuration
    cache_ttl: int = Field(default=604800, ge=0)  # 7 days

    # Third-party API Configuration
    openai_api_key: str | None = Field(default=None)
    openai_model: str = Field(default="gpt-4")

    # Logging
    log_level: str = Field(default="INFO")

    # Configuration file path (optional)
    config_file: str | None = Field(default=None, description="配置文件路径")

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, v: str) -> str:
        """验证日志级别"""
        valid_levels = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        v_upper = v.upper()
        if v_upper not in valid_levels:
            raise ValueError(
                f"Invalid log level: {v}. Must be one of {valid_levels}"
            )
        return v_upper

    @field_validator("cache_ttl")
    @classmethod
    def validate_cache_ttl(cls, v: int) -> int:
        """验证缓存 TTL"""
        if v < 0:
            raise ValueError(f"Cache TTL must be non-negative, got {v}")
        return v


def load_config(config_path: str | Path) -> ModerationConfig:
    """
    从 YAML 或 JSON 文件加载配置

    支持的文件格式：
    - YAML (.yaml, .yml)
    - JSON (.json)

    Args:
        config_path: 配置文件路径

    Returns:
        ModerationConfig 实例

    Raises:
        FileNotFoundError: 配置文件不存在
        ValueError: 配置文件格式不支持或内容无效
        yaml.YAMLError: YAML 解析错误
        json.JSONDecodeError: JSON 解析错误

    Examples:
        >>> # 加载 YAML 配置
        >>> config = load_config("config.yaml")

        >>> # 加载 JSON 配置
        >>> config = load_config("config.json")

        >>> # 使用 Path 对象
        >>> from pathlib import Path
        >>> config = load_config(Path("config/settings.yaml"))
    """
    config_path = Path(config_path)

    if not config_path.exists():
        raise FileNotFoundError(f"Configuration file not found: {config_path}")

    logger.info(f"Loading configuration from {config_path}")

    # 读取文件内容
    with open(config_path, "r", encoding="utf-8") as f:
        content = f.read()

    # 根据文件扩展名解析
    suffix = config_path.suffix.lower()

    if suffix in [".yaml", ".yml"]:
        try:
            data = yaml.safe_load(content)
        except yaml.YAMLError as e:
            raise ValueError(f"Failed to parse YAML file: {e}") from e
    elif suffix == ".json":
        try:
            data = json.loads(content)
        except json.JSONDecodeError as e:
            raise ValueError(f"Failed to parse JSON file: {e}") from e
    else:
        raise ValueError(
            f"Unsupported configuration file format: {suffix}. "
            f"Supported formats: .yaml, .yml, .json"
        )

    if data is None:
        data = {}

    # 验证并创建配置对象
    try:
        config = ModerationConfig(**data)
        logger.info(
            f"Configuration loaded successfully: "
            f"{len(config.plugins)} plugins, "
            f"{len(config.policies)} policies"
        )
        return config
    except Exception as e:
        raise ValueError(f"Invalid configuration: {e}") from e


def validate_config(config: ModerationConfig) -> None:
    """
    验证配置的完整性和一致性

    检查项：
    1. 默认策略是否存在
    2. 默认维度对应的插件是否存在且启用
    3. 插件配置的合理性
    4. 策略配置的合理性

    Args:
        config: 要验证的配置对象

    Raises:
        ValueError: 配置无效时抛出异常

    Examples:
        >>> config = load_config("config.yaml")
        >>> validate_config(config)  # 如果配置有效，不抛出异常
    """
    errors = []

    # 1. 验证默认策略存在
    if config.default_policy not in config.policies:
        errors.append(
            f"Default policy '{config.default_policy}' not found in policies. "
            f"Available policies: {list(config.policies.keys())}"
        )

    # 2. 验证默认维度对应的插件存在且启用
    for dimension in config.default_dimensions:
        if dimension not in config.plugins:
            errors.append(
                f"Default dimension '{dimension}' not found in plugins. "
                f"Available plugins: {list(config.plugins.keys())}"
            )
        elif not config.plugins[dimension].enabled:
            errors.append(
                f"Default dimension '{dimension}' is disabled in plugin configuration"
            )

    # 3. 验证插件配置
    for plugin_name, plugin_config in config.plugins.items():
        # 验证阈值关系
        if plugin_config.retrieval_threshold < plugin_config.threshold:
            errors.append(
                f"Plugin '{plugin_name}': retrieval_threshold "
                f"({plugin_config.retrieval_threshold}) should be >= threshold "
                f"({plugin_config.threshold})"
            )

    # 4. 验证策略配置
    for policy_name, policy_config in config.policies.items():
        # 验证优先级顺序包含所有必需的标签
        required_labels = {"reject", "rewrite", "warn", "pass"}
        provided_labels = set(policy_config.priority_order)
        if not required_labels.issubset(provided_labels):
            missing = required_labels - provided_labels
            errors.append(
                f"Policy '{policy_name}': priority_order missing required labels: {missing}"
            )

    # 如果有错误，抛出异常
    if errors:
        error_msg = "Configuration validation failed:\n" + "\n".join(
            f"  - {error}" for error in errors
        )
        raise ValueError(error_msg)

    logger.info("Configuration validation passed")


def merge_configs(
    base_config: ModerationConfig,
    override_config: dict[str, Any],
) -> ModerationConfig:
    """
    合并配置

    将 override_config 中的值覆盖到 base_config 中。
    用于支持配置的分层和继承。

    Args:
        base_config: 基础配置
        override_config: 覆盖配置（字典格式）

    Returns:
        合并后的新配置对象

    Examples:
        >>> base = load_config("base.yaml")
        >>> override = {"default_policy": "strict"}
        >>> merged = merge_configs(base, override)
    """
    # 将基础配置转换为字典
    base_dict = base_config.model_dump()

    # 深度合并
    def deep_merge(base: dict, override: dict) -> dict:
        result = base.copy()
        for key, value in override.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = deep_merge(result[key], value)
            else:
                result[key] = value
        return result

    merged_dict = deep_merge(base_dict, override_config)

    # 创建新的配置对象
    return ModerationConfig(**merged_dict)


def load_config_with_env(
    config_path: str | Path | None = None,
) -> tuple[Settings, ModerationConfig]:
    """
    加载完整配置（环境变量 + 配置文件）

    优先级：环境变量 > 配置文件 > 默认值

    Args:
        config_path: 配置文件路径，如果为 None，则只使用环境变量和默认值

    Returns:
        (Settings, ModerationConfig) 元组

    Examples:
        >>> # 只使用环境变量和默认值
        >>> settings, moderation_config = load_config_with_env()

        >>> # 使用配置文件
        >>> settings, moderation_config = load_config_with_env("config.yaml")

        >>> # 从环境变量指定配置文件
        >>> # export MODERATION_CONFIG_FILE=config.yaml
        >>> settings, moderation_config = load_config_with_env()
    """
    # 1. 加载环境变量配置
    settings = Settings()

    # 2. 如果环境变量中指定了配置文件，使用它
    if config_path is None and settings.config_file:
        config_path = settings.config_file

    # 3. 加载配置文件（如果存在）
    if config_path:
        moderation_config = load_config(config_path)
        validate_config(moderation_config)
    else:
        # 使用默认配置
        moderation_config = ModerationConfig()
        logger.info("Using default moderation configuration")

    return settings, moderation_config


# Global settings instance
settings = Settings()
