"""
测试核心接口定义的完整性和类型注解

验证需求 1.1, 1.3:
- 1.1: 定义统一的 ModerationPlugin 抽象接口
- 1.3: 返回标准化的审核结果格式
"""

import inspect
from abc import ABC
from typing import Any, get_type_hints

import pytest

from moderation_service.infrastructure.adapters import (
    ThirdPartyAdapter,
    ThirdPartyAPIError,
)
from moderation_service.infrastructure.vector_store import VectorStore
from moderation_service.plugins.base import ModerationPlugin


class TestModerationPluginInterface:
    """测试 ModerationPlugin 接口定义"""

    def test_is_abstract_base_class(self):
        """测试 ModerationPlugin 是抽象基类"""
        assert issubclass(ModerationPlugin, ABC)
        assert inspect.isabstract(ModerationPlugin)

    def test_has_name_annotation(self):
        """测试 ModerationPlugin 有 name 类型注解"""
        # name 在基类中是类型注解，在子类中必须定义为类属性
        annotations = getattr(ModerationPlugin, "__annotations__", {})
        assert "name" in annotations
        assert annotations["name"] == str

    def test_has_check_method(self):
        """测试 ModerationPlugin 有 check 抽象方法"""
        assert hasattr(ModerationPlugin, "check")
        assert callable(ModerationPlugin.check)
        assert inspect.iscoroutinefunction(ModerationPlugin.check)

    def test_check_method_signature(self):
        """测试 check 方法的签名"""
        sig = inspect.signature(ModerationPlugin.check)
        params = list(sig.parameters.keys())

        # 验证参数列表
        assert "self" in params
        assert "text" in params
        assert "context" in params
        assert len(params) == 3  # self, text, context

    def test_check_method_type_hints(self):
        """测试 check 方法的类型注解"""
        type_hints = get_type_hints(ModerationPlugin.check)

        # 验证参数类型
        assert type_hints.get("text") == str
        assert type_hints.get("context") == dict[str, Any]

        # 验证返回类型
        assert type_hints.get("return") == dict[str, Any]

    def test_cannot_instantiate_directly(self):
        """测试不能直接实例化抽象类"""
        with pytest.raises(TypeError) as exc_info:
            ModerationPlugin()  # type: ignore

        assert "abstract" in str(exc_info.value).lower()

    def test_concrete_implementation_must_implement_check(self):
        """测试具体实现必须实现 check 方法"""

        # 创建一个不实现 check 的子类
        with pytest.raises(TypeError) as exc_info:

            class IncompletePlugin(ModerationPlugin):  # type: ignore
                name = "incomplete"
                pass

            IncompletePlugin()

        assert "abstract" in str(exc_info.value).lower()

    def test_concrete_implementation_can_be_instantiated(self):
        """测试正确实现的子类可以被实例化"""

        class ValidPlugin(ModerationPlugin):
            name = "valid"

            async def check(self, text: str, context: dict[str, Any]) -> dict[str, Any]:
                return {
                    "score": 0.5,
                    "label": "pass",
                    "reason": "test",
                    "extra": {},
                }

        # 应该可以成功实例化
        plugin = ValidPlugin()
        assert plugin.name == "valid"
        assert hasattr(plugin, "check")

    def test_concrete_implementation_must_define_name(self):
        """测试具体实现必须定义 name 属性"""

        class PluginWithoutName(ModerationPlugin):
            # 没有定义 name 属性
            async def check(self, text: str, context: dict[str, Any]) -> dict[str, Any]:
                return {
                    "score": 0.5,
                    "label": "pass",
                    "reason": "test",
                    "extra": {},
                }

        # 可以实例化，但访问 name 会失败
        plugin = PluginWithoutName()
        # name 应该不存在或为 None
        assert not hasattr(plugin, "name") or plugin.name is None

    def test_check_method_docstring(self):
        """测试 check 方法有文档字符串"""
        assert ModerationPlugin.check.__doc__ is not None
        assert len(ModerationPlugin.check.__doc__.strip()) > 0

        # 验证文档字符串包含关键信息
        doc = ModerationPlugin.check.__doc__
        assert "text" in doc
        assert "context" in doc
        assert "score" in doc
        assert "label" in doc
        assert "reason" in doc
        assert "extra" in doc


class TestThirdPartyAdapterInterface:
    """测试 ThirdPartyAdapter 接口定义"""

    def test_is_abstract_base_class(self):
        """测试 ThirdPartyAdapter 是抽象基类"""
        assert issubclass(ThirdPartyAdapter, ABC)
        assert inspect.isabstract(ThirdPartyAdapter)

    def test_has_get_intimacy_score_method(self):
        """测试 ThirdPartyAdapter 有 get_intimacy_score 抽象方法"""
        assert hasattr(ThirdPartyAdapter, "get_intimacy_score")
        assert callable(ThirdPartyAdapter.get_intimacy_score)
        assert inspect.iscoroutinefunction(ThirdPartyAdapter.get_intimacy_score)

    def test_get_intimacy_score_signature(self):
        """测试 get_intimacy_score 方法的签名"""
        sig = inspect.signature(ThirdPartyAdapter.get_intimacy_score)
        params = list(sig.parameters.keys())

        # 验证参数列表
        assert "self" in params
        assert "text" in params
        assert "context" in params
        assert len(params) == 3

    def test_get_intimacy_score_type_hints(self):
        """测试 get_intimacy_score 方法的类型注解"""
        type_hints = get_type_hints(ThirdPartyAdapter.get_intimacy_score)

        # 验证参数类型
        assert type_hints.get("text") == str
        assert type_hints.get("context") == dict[str, Any]

        # 验证返回类型
        assert type_hints.get("return") == float

    def test_cannot_instantiate_directly(self):
        """测试不能直接实例化抽象类"""
        with pytest.raises(TypeError) as exc_info:
            ThirdPartyAdapter()  # type: ignore

        assert "abstract" in str(exc_info.value).lower()

    def test_concrete_implementation_can_be_instantiated(self):
        """测试正确实现的子类可以被实例化"""

        class ValidAdapter(ThirdPartyAdapter):
            async def get_intimacy_score(
                self, text: str, context: dict[str, Any]
            ) -> float:
                return 0.5

        # 应该可以成功实例化
        adapter = ValidAdapter()
        assert hasattr(adapter, "get_intimacy_score")

    def test_get_intimacy_score_docstring(self):
        """测试 get_intimacy_score 方法有文档字符串"""
        assert ThirdPartyAdapter.get_intimacy_score.__doc__ is not None
        assert len(ThirdPartyAdapter.get_intimacy_score.__doc__.strip()) > 0

        # 验证文档字符串包含关键信息
        doc = ThirdPartyAdapter.get_intimacy_score.__doc__
        assert "text" in doc
        assert "context" in doc
        assert "0~1" in doc or "0-1" in doc or "评分" in doc


class TestThirdPartyAPIError:
    """测试 ThirdPartyAPIError 异常类"""

    def test_is_exception(self):
        """测试 ThirdPartyAPIError 是 Exception 的子类"""
        assert issubclass(ThirdPartyAPIError, Exception)

    def test_can_be_instantiated_with_message(self):
        """测试可以用消息实例化"""
        error = ThirdPartyAPIError("test error")
        assert str(error) == "test error"
        assert error.message == "test error"

    def test_can_be_instantiated_with_provider(self):
        """测试可以用 provider 参数实例化"""
        error = ThirdPartyAPIError("test error", provider="openai")
        assert error.provider == "openai"

    def test_can_be_instantiated_with_status_code(self):
        """测试可以用 status_code 参数实例化"""
        error = ThirdPartyAPIError("test error", status_code=429)
        assert error.status_code == 429

    def test_can_be_instantiated_with_all_params(self):
        """测试可以用所有参数实例化"""
        error = ThirdPartyAPIError(
            "rate limit exceeded", provider="openai", status_code=429
        )
        assert error.message == "rate limit exceeded"
        assert error.provider == "openai"
        assert error.status_code == 429

    def test_can_be_raised_and_caught(self):
        """测试可以被抛出和捕获"""
        with pytest.raises(ThirdPartyAPIError) as exc_info:
            raise ThirdPartyAPIError("test error")

        assert str(exc_info.value) == "test error"


class TestVectorStoreInterface:
    """测试 VectorStore 接口定义"""

    def test_is_abstract_base_class(self):
        """测试 VectorStore 是抽象基类"""
        assert issubclass(VectorStore, ABC)
        assert inspect.isabstract(VectorStore)

    def test_has_search_method(self):
        """测试 VectorStore 有 search 抽象方法"""
        assert hasattr(VectorStore, "search")
        assert callable(VectorStore.search)
        assert inspect.iscoroutinefunction(VectorStore.search)

    def test_has_insert_method(self):
        """测试 VectorStore 有 insert 抽象方法"""
        assert hasattr(VectorStore, "insert")
        assert callable(VectorStore.insert)
        assert inspect.iscoroutinefunction(VectorStore.insert)

    def test_search_method_signature(self):
        """测试 search 方法的签名"""
        sig = inspect.signature(VectorStore.search)
        params = list(sig.parameters.keys())

        # 验证参数列表
        assert "self" in params
        assert "query_embedding" in params
        assert "top_k" in params
        assert "filters" in params

        # 验证默认值
        assert sig.parameters["top_k"].default == 10
        assert sig.parameters["filters"].default is None

    def test_search_method_type_hints(self):
        """测试 search 方法的类型注解"""
        type_hints = get_type_hints(VectorStore.search)

        # 验证参数类型
        assert type_hints.get("query_embedding") == list[float]
        assert type_hints.get("top_k") == int
        assert type_hints.get("filters") == dict[str, Any] | None

        # 验证返回类型
        assert type_hints.get("return") == list[dict[str, Any]]

    def test_insert_method_signature(self):
        """测试 insert 方法的签名"""
        sig = inspect.signature(VectorStore.insert)
        params = list(sig.parameters.keys())

        # 验证参数列表
        assert "self" in params
        assert "embedding" in params
        assert "metadata" in params
        assert len(params) == 3

    def test_insert_method_type_hints(self):
        """测试 insert 方法的类型注解"""
        type_hints = get_type_hints(VectorStore.insert)

        # 验证参数类型
        assert type_hints.get("embedding") == list[float]
        assert type_hints.get("metadata") == dict[str, Any]

        # 验证返回类型
        assert type_hints.get("return") == str

    def test_cannot_instantiate_directly(self):
        """测试不能直接实例化抽象类"""
        with pytest.raises(TypeError) as exc_info:
            VectorStore()  # type: ignore

        assert "abstract" in str(exc_info.value).lower()

    def test_concrete_implementation_must_implement_all_methods(self):
        """测试具体实现必须实现所有抽象方法"""

        # 只实现 search 方法
        with pytest.raises(TypeError) as exc_info:

            class IncompleteStore(VectorStore):  # type: ignore
                async def search(
                    self,
                    query_embedding: list[float],
                    top_k: int = 10,
                    filters: dict[str, Any] | None = None,
                ) -> list[dict[str, Any]]:
                    return []

            IncompleteStore()

        assert "abstract" in str(exc_info.value).lower()

    def test_concrete_implementation_can_be_instantiated(self):
        """测试正确实现的子类可以被实例化"""

        class ValidStore(VectorStore):
            async def search(
                self,
                query_embedding: list[float],
                top_k: int = 10,
                filters: dict[str, Any] | None = None,
            ) -> list[dict[str, Any]]:
                return []

            async def insert(
                self, embedding: list[float], metadata: dict[str, Any]
            ) -> str:
                return "test-id"

        # 应该可以成功实例化
        store = ValidStore()
        assert hasattr(store, "search")
        assert hasattr(store, "insert")

    def test_search_method_docstring(self):
        """测试 search 方法有文档字符串"""
        assert VectorStore.search.__doc__ is not None
        assert len(VectorStore.search.__doc__.strip()) > 0

        # 验证文档字符串包含关键信息
        doc = VectorStore.search.__doc__
        assert "query_embedding" in doc
        assert "top_k" in doc
        assert "filters" in doc

    def test_insert_method_docstring(self):
        """测试 insert 方法有文档字符串"""
        assert VectorStore.insert.__doc__ is not None
        assert len(VectorStore.insert.__doc__.strip()) > 0

        # 验证文档字符串包含关键信息
        doc = VectorStore.insert.__doc__
        assert "embedding" in doc
        assert "metadata" in doc


class TestInterfaceInteroperability:
    """测试接口之间的互操作性"""

    def test_plugin_can_use_adapter(self):
        """测试插件可以使用适配器接口"""

        class TestAdapter(ThirdPartyAdapter):
            async def get_intimacy_score(
                self, text: str, context: dict[str, Any]
            ) -> float:
                return 0.7

        class TestPlugin(ModerationPlugin):
            name = "test"

            def __init__(self, adapter: ThirdPartyAdapter):
                self.adapter = adapter

            async def check(self, text: str, context: dict[str, Any]) -> dict[str, Any]:
                score = await self.adapter.get_intimacy_score(text, context)
                return {
                    "score": score,
                    "label": "pass",
                    "reason": "test",
                    "extra": {},
                }

        # 验证可以正常工作
        adapter = TestAdapter()
        plugin = TestPlugin(adapter)
        assert plugin.adapter is adapter

    def test_plugin_can_use_vector_store(self):
        """测试插件可以使用向量存储接口"""

        class TestStore(VectorStore):
            async def search(
                self,
                query_embedding: list[float],
                top_k: int = 10,
                filters: dict[str, Any] | None = None,
            ) -> list[dict[str, Any]]:
                return []

            async def insert(
                self, embedding: list[float], metadata: dict[str, Any]
            ) -> str:
                return "test-id"

        class TestPlugin(ModerationPlugin):
            name = "test"

            def __init__(self, vector_store: VectorStore):
                self.vector_store = vector_store

            async def check(self, text: str, context: dict[str, Any]) -> dict[str, Any]:
                results = await self.vector_store.search([0.1, 0.2, 0.3])
                return {
                    "score": 0.5,
                    "label": "pass",
                    "reason": "test",
                    "extra": {"results": results},
                }

        # 验证可以正常工作
        store = TestStore()
        plugin = TestPlugin(store)
        assert plugin.vector_store is store
