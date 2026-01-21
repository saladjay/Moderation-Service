# Configuration Guide

This guide explains how to configure the Moderation Service using environment variables, configuration files, or a combination of both.

## Configuration Priority

The service loads configuration from multiple sources with the following priority (highest to lowest):

1. **Environment Variables** - Highest priority
2. **Configuration File** (YAML/JSON)
3. **Default Values** - Lowest priority

## Environment Variables

All environment variables must be prefixed with `MODERATION_`.

### Infrastructure Settings

```bash
# Redis Configuration
MODERATION_REDIS_URL=redis://localhost:6379/0

# Qdrant Vector Store Configuration
MODERATION_QDRANT_URL=http://localhost:6333
MODERATION_QDRANT_API_KEY=your_api_key_here
MODERATION_QDRANT_COLLECTION_NAME=intimacy_samples

# PostgreSQL Database Configuration
MODERATION_DATABASE_URL=postgresql://user:password@localhost:5432/moderation

# Embedding Configuration
MODERATION_EMBEDDING_MODEL=text-embedding-3-large
MODERATION_EMBEDDING_VERSION=v2025_01
MODERATION_ACTIVE_PROFILE_VERSION=v2.0

# Cache Configuration
MODERATION_CACHE_TTL=604800  # 7 days in seconds

# Third-party API Configuration (Optional)
MODERATION_OPENAI_API_KEY=sk-...
MODERATION_OPENAI_MODEL=gpt-4

# Logging
MODERATION_LOG_LEVEL=INFO  # DEBUG, INFO, WARNING, ERROR, CRITICAL

# Configuration File Path (Optional)
MODERATION_CONFIG_FILE=config.yaml
```

### Using .env File

Create a `.env` file in your project root:

```bash
cp .env.example .env
# Edit .env with your settings
```

The service will automatically load the `.env` file if it exists.

## Configuration Files

Configuration files allow you to define plugin and policy settings. Supported formats:

- **YAML** (`.yaml`, `.yml`)
- **JSON** (`.json`)

### YAML Configuration Example

```yaml
# config.yaml
plugins:
  intimacy:
    enabled: true
    threshold: 0.6
    retrieval_threshold: 0.95
    use_vector_store: true
    use_cache: true
    use_third_party: false

policies:
  default:
    name: default
    description: "Balanced policy for general use"
    priority_order:
      - reject
      - rewrite
      - warn
      - pass

  strict:
    name: strict
    description: "Strict policy for sensitive content"
    priority_order:
      - reject
      - rewrite
      - warn
      - pass

default_policy: default
default_dimensions:
  - intimacy
```

### JSON Configuration Example

```json
{
  "plugins": {
    "intimacy": {
      "enabled": true,
      "threshold": 0.6,
      "retrieval_threshold": 0.95,
      "use_vector_store": true,
      "use_cache": true,
      "use_third_party": false
    }
  },
  "policies": {
    "default": {
      "name": "default",
      "description": "Balanced policy for general use",
      "priority_order": ["reject", "rewrite", "warn", "pass"]
    }
  },
  "default_policy": "default",
  "default_dimensions": ["intimacy"]
}
```

### Loading Configuration Files

#### Method 1: Via Environment Variable

```bash
export MODERATION_CONFIG_FILE=config.yaml
```

#### Method 2: Programmatically

```python
from moderation_service.utils.config import load_config_with_env

# Load with specific config file
settings, moderation_config = load_config_with_env("config.yaml")

# Load from environment variable or defaults
settings, moderation_config = load_config_with_env()
```

## Plugin Configuration

### Plugin Settings

Each plugin can be configured with the following settings:

| Setting | Type | Default | Description |
|---------|------|---------|-------------|
| `enabled` | bool | `true` | Enable/disable the plugin |
| `threshold` | float | `0.6` | Moderation threshold (0.0-1.0) |
| `retrieval_threshold` | float | `0.95` | Vector retrieval similarity threshold |
| `use_vector_store` | bool | `true` | Enable vector store for sample retrieval |
| `use_cache` | bool | `true` | Enable Redis cache for third-party API results |
| `use_third_party` | bool | `false` | Enable third-party API calls |

### Example: Disable a Plugin

**Requirement 1.4**: Support enabling/disabling specific moderation plugins through configuration.

```yaml
plugins:
  intimacy:
    enabled: false  # Disable intimacy checking
```

### Example: Adjust Thresholds

```yaml
plugins:
  intimacy:
    enabled: true
    threshold: 0.7              # More strict moderation
    retrieval_threshold: 0.98   # Higher similarity required for retrieval
```

### Example: Enable Third-party API

```yaml
plugins:
  intimacy:
    enabled: true
    use_third_party: true  # Enable OpenAI API calls
```

## Policy Configuration

### Policy Settings

Each policy defines how moderation results are combined into a final decision:

| Setting | Type | Description |
|---------|------|-------------|
| `name` | string | Policy name (must be unique) |
| `description` | string | Human-readable description |
| `priority_order` | list[string] | Decision priority order |

### Priority Order

The `priority_order` defines which label takes precedence when multiple plugins return different results. Must include all four labels:

- `reject` - Content should be rejected
- `rewrite` - Content should be rewritten
- `warn` - Content should trigger a warning
- `pass` - Content is acceptable

### Example: Custom Policy

**Requirement 8.7**: Support defining different policy rules through configuration files.

```yaml
policies:
  custom:
    name: custom
    description: "Custom policy for specific use case"
    priority_order:
      - reject    # Highest priority
      - warn
      - pass
      - rewrite   # Lowest priority

default_policy: custom
```

### Built-in Policies

The service includes three built-in policies:

#### Default Policy (Balanced)

```yaml
default:
  priority_order: [reject, rewrite, warn, pass]
```

#### Strict Policy (Conservative)

```yaml
strict:
  priority_order: [reject, rewrite, warn, pass]
```

#### Permissive Policy (Lenient)

```yaml
permissive:
  priority_order: [reject, warn, pass, rewrite]
```

## Configuration Validation

The service automatically validates configuration on load. Common validation errors:

### Invalid Threshold

```
ValueError: Threshold must be between 0.0 and 1.0, got 1.5
```

**Fix**: Ensure all thresholds are in the range [0.0, 1.0].

### Default Policy Not Found

```
ValueError: Default policy 'custom' not found in policies
```

**Fix**: Ensure the `default_policy` references an existing policy name.

### Default Dimension Disabled

```
ValueError: Default dimension 'intimacy' is disabled in plugin configuration
```

**Fix**: Either enable the plugin or remove it from `default_dimensions`.

### Retrieval Threshold Too Low

```
ValueError: retrieval_threshold (0.7) should be >= threshold (0.8)
```

**Fix**: Ensure `retrieval_threshold >= threshold` for each plugin.

## Complete Configuration Example

### config.yaml

```yaml
# Plugin Configuration
plugins:
  intimacy:
    enabled: true
    threshold: 0.7
    retrieval_threshold: 0.95
    use_vector_store: true
    use_cache: true
    use_third_party: true

# Policy Configuration
policies:
  default:
    name: default
    description: "Balanced policy"
    priority_order: [reject, rewrite, warn, pass]
  
  strict:
    name: strict
    description: "Strict policy for sensitive content"
    priority_order: [reject, rewrite, warn, pass]
  
  permissive:
    name: permissive
    description: "Permissive policy for casual content"
    priority_order: [reject, warn, pass, rewrite]

# Default Settings
default_policy: default
default_dimensions:
  - intimacy
```

### .env

```bash
# Infrastructure
MODERATION_REDIS_URL=redis://localhost:6379/0
MODERATION_QDRANT_URL=http://localhost:6333
MODERATION_DATABASE_URL=postgresql://user:password@localhost:5432/moderation

# Embedding
MODERATION_EMBEDDING_MODEL=text-embedding-3-large
MODERATION_EMBEDDING_VERSION=v2025_01
MODERATION_ACTIVE_PROFILE_VERSION=v2.0

# Third-party API
MODERATION_OPENAI_API_KEY=sk-...
MODERATION_OPENAI_MODEL=gpt-4

# Logging
MODERATION_LOG_LEVEL=INFO

# Config File
MODERATION_CONFIG_FILE=config.yaml
```

## Programmatic Usage

### Load Configuration

```python
from moderation_service.utils.config import (
    load_config,
    load_config_with_env,
    validate_config,
)

# Method 1: Load from file only
config = load_config("config.yaml")
validate_config(config)

# Method 2: Load with environment variables
settings, moderation_config = load_config_with_env("config.yaml")
```

### Merge Configurations

```python
from moderation_service.utils.config import merge_configs

# Load base configuration
base_config = load_config("base.yaml")

# Override specific settings
override = {
    "default_policy": "strict",
    "plugins": {
        "intimacy": {
            "threshold": 0.8
        }
    }
}

# Merge configurations
merged_config = merge_configs(base_config, override)
validate_config(merged_config)
```

### Access Settings

```python
from moderation_service.utils.config import Settings

# Load settings from environment
settings = Settings()

print(settings.redis_url)
print(settings.log_level)
print(settings.cache_ttl)
```

## Best Practices

1. **Security**: Store sensitive information (API keys, database passwords) in environment variables, not configuration files.

2. **Version Control**: Commit example configuration files (`.example.yaml`), but not actual configuration files with secrets.

3. **Validation**: Always validate configuration after loading:
   ```python
   config = load_config("config.yaml")
   validate_config(config)  # Raises ValueError if invalid
   ```

4. **Environment-specific Configs**: Use different configuration files for different environments:
   ```bash
   # Development
   MODERATION_CONFIG_FILE=config.dev.yaml
   
   # Production
   MODERATION_CONFIG_FILE=config.prod.yaml
   ```

5. **Configuration Hierarchy**: Use configuration files for plugin/policy settings, and environment variables for infrastructure settings.

## Troubleshooting

### Configuration Not Loading

**Problem**: Changes to configuration file are not reflected.

**Solution**: Ensure the `MODERATION_CONFIG_FILE` environment variable points to the correct file, or pass the file path explicitly:

```python
settings, config = load_config_with_env("path/to/config.yaml")
```

### Environment Variables Not Working

**Problem**: Environment variables are not being recognized.

**Solution**: Ensure all environment variables are prefixed with `MODERATION_`:

```bash
# Wrong
REDIS_URL=redis://localhost:6379/0

# Correct
MODERATION_REDIS_URL=redis://localhost:6379/0
```

### Validation Errors

**Problem**: Configuration validation fails with cryptic errors.

**Solution**: Check the error message carefully. Common issues:
- Threshold values outside [0.0, 1.0]
- Missing required policy labels
- Default policy/dimension not found
- Retrieval threshold less than moderation threshold

## See Also

- [API Documentation](API.md)
- [Developer Guide](DEVELOPER_GUIDE.md)
- [Error Handling](error_handling_implementation.md)
