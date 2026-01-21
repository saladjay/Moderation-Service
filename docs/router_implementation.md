# 维度路由器实现文档

## 概述

维度路由器（Dimension Router）是 Moderation Service 的核心组件之一，负责管理审核插件的注册、实例化和配置。它提供了一个灵活的插件系统，支持动态添加新的审核维度。

## 实现的功能

### 1. 插件注册表 (PLUGIN_REGISTRY)

一个全局字典，映射审核维度名称到插件类：

```python
PLUGIN_REGISTRY: dict[str, Type[ModerationPlugin]] = {
    "intimacy": IntimacyChecker,
    # 未来可扩展其他维度
}
```

**验证需求：1.2** - 支持通过配置启用或禁用特定审核插件

### 2. build_plugins 函数

根据配置构建审核插件实例列表：

```python
def build_plugins(
    dimensions: list[str] | None = None,
    config: dict[str, Any] | None = None,
) -> list[ModerationPlugin]:
    """构建审核插件实例列表"""
```

**功能特性：**
- 支持指定要启用的维度列表
- 支持为每个插件传入自定义配置
- 如果不指定维度，默认启用所有已注册的插件
- 验证请求的维度是否已注册
- 保持插件构建顺序

**验证需求：1.2, 1.4** - 支持通过配置启用或禁用特定审核插件

### 3. register_plugin 函数

动态注册新的审核插件：

```python
def register_plugin(
    dimension: str, 
    plugin_class: Type[ModerationPlugin]
) -> None:
    """注册新的审核插件"""
```

**功能特性：**
- 验证插件类必须继承自 ModerationPlugin
- 支持覆盖已存在的维度（会发出警告）
- 注册后的插件可立即被 build_plugins 使用

### 4. get_available_dimensions 函数

获取所有可用的审核维度：

```python
def get_available_dimensions() -> list[str]:
    """获取所有可用的审核维度"""
```

## 使用示例

### 基础使用

```python
from moderation_service.core.router import build_plugins

# 构建所有插件
plugins = build_plugins()

# 只构建特定维度
plugins = build_plugins(dimensions=["intimacy"])
```

### 使用配置

```python
config = {
    "intimacy": {
        "threshold": 0.7,
        "retrieval_threshold": 0.98,
        "vector_store": my_vector_store,
        "cache": my_cache,
    }
}

plugins = build_plugins(dimensions=["intimacy"], config=config)
```

### 注册自定义插件

```python
from moderation_service.core.router import register_plugin
from moderation_service.plugins.base import ModerationPlugin

class CustomChecker(ModerationPlugin):
    name = "custom"
    
    async def check(self, text: str, context: dict) -> dict:
        return {
            "score": 0.5,
            "label": "pass",
            "reason": "custom check",
            "extra": {}
        }

# 注册插件
register_plugin("custom", CustomChecker)

# 使用插件
plugins = build_plugins(dimensions=["custom"])
```

## 错误处理

### 未知维度

当请求的维度不在注册表中时，会抛出 `ValueError`：

```python
try:
    build_plugins(dimensions=["unknown"])
except ValueError as e:
    print(f"Error: {e}")
    # Error: Unknown dimensions: ['unknown']. Available dimensions: ['intimacy']
```

### 非插件类

当尝试注册非 ModerationPlugin 子类时，会抛出 `TypeError`：

```python
class NotAPlugin:
    pass

try:
    register_plugin("invalid", NotAPlugin)
except TypeError as e:
    print(f"Error: {e}")
    # Error: Plugin class must inherit from ModerationPlugin, got NotAPlugin
```

## 测试覆盖

实现了全面的单元测试，覆盖以下场景：

### 插件注册表测试
- ✅ 注册表包含亲密度插件
- ✅ 注册表是字典类型
- ✅ 注册表的值都是插件类

### build_plugins 测试
- ✅ 未指定维度时构建所有插件
- ✅ 构建特定插件
- ✅ 使用配置构建插件
- ✅ 不提供配置时使用默认参数
- ✅ 构建未知维度时抛出错误
- ✅ 构建多个未知维度时抛出错误
- ✅ 混合已知和未知维度时抛出错误
- ✅ 空维度列表返回空插件列表
- ✅ 构建插件时保持顺序

### register_plugin 测试
- ✅ 注册新插件
- ✅ 注册已存在的维度会覆盖
- ✅ 注册非插件类时抛出错误
- ✅ 注册的插件可以被 build_plugins 使用

### get_available_dimensions 测试
- ✅ 返回维度列表
- ✅ 包含亲密度维度
- ✅ 反映注册表的变化

### 集成测试
- ✅ 构建并使用插件
- ✅ 部分配置
- ✅ 构建多个插件并使用不同配置

**测试结果：22 个测试全部通过**

## 文件结构

```
moderation_service/
├── core/
│   ├── router.py              # 路由器实现
│   └── __init__.py            # 导出路由器函数
tests/
├── unit/
│   └── test_router.py         # 路由器单元测试
examples/
└── router_example.py          # 使用示例
```

## 与其他组件的集成

路由器与以下组件协作：

1. **ModerationPlugin** - 所有插件必须实现的基类
2. **IntimacyChecker** - 当前唯一注册的插件
3. **PipelineExecutor** - 使用路由器构建的插件列表执行审核
4. **ModerationService** - 主服务类使用路由器初始化插件

## 未来扩展

路由器设计支持以下扩展：

1. **新增审核维度**：只需实现 ModerationPlugin 接口并注册
2. **插件优先级**：可以扩展支持插件执行顺序的优先级配置
3. **插件依赖**：可以扩展支持插件间的依赖关系
4. **动态加载**：可以扩展支持从配置文件或外部模块动态加载插件

## 验证的需求

- ✅ **需求 1.2**：支持通过配置启用或禁用特定审核插件
- ✅ **需求 1.4**：支持通过配置启用或禁用特定审核插件

## 总结

维度路由器成功实现了插件注册表和构建功能，提供了灵活的插件管理机制。通过全面的测试验证了功能的正确性，并提供了清晰的使用示例。该实现为未来扩展新的审核维度奠定了坚实的基础。
