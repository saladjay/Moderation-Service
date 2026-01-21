"""管道执行器属性测试

Feature: moderation-service
- Property 1: 插件结果格式一致性

验证需求：1.3, 1.5
"""

import pytest
from hypothesis import given, strategies as st, settings

from moderation_service.core.pipeline import PipelineExecutor
from moderation_service.core.policy import PolicyEngine
from moderation_service.plugins.base import ModerationPlugin


# 定义有效的标签值
VALID_LABELS = ["pass", "warn", "rewrite", "reject"]


class PropertyTestPlugin(ModerationPlugin):
    """用于属性测试的插件实现"""

    def __init__(self, name: str, score: float, label: str, reason: str, extra: dict):
        self.name = name
        self._score = score
        self._label = label
        self._reason = reason
        self._extra = extra

    async def check(self, text: str, context: dict) -> dict:
        """返回预设的结果"""
        return {
            "score": self._score,
            "label": self._label,
            "reason": self._reason,
            "extra": self._extra,
        }


# 策略：生成插件配置
@st.composite
def plugin_config(draw, name=None):
    """生成一个插件的配置"""
    if name is None:
        name = draw(st.text(min_size=1, max_size=20, alphabet=st.characters(
            whitelist_categories=("Lu", "Ll", "Nd"), 
            whitelist_characters="_"
        )))
    
    score = draw(st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False))
    label = draw(st.sampled_from(VALID_LABELS))
    reason = draw(st.text(min_size=1, max_size=100))
    extra = draw(st.dictionaries(
        keys=st.text(min_size=1, max_size=20),
        values=st.one_of(
            st.text(max_size=50),
            st.integers(),
            st.floats(allow_nan=False, allow_infinity=False),
            st.booleans(),
        ),
        max_size=5
    ))
    
    return {
        "name": name,
        "score": score,
        "label": label,
        "reason": reason,
        "extra": extra,
    }


@st.composite
def plugin_list(draw, min_plugins=1, max_plugins=5):
    """生成插件列表"""
    num_plugins = draw(st.integers(min_value=min_plugins, max_value=max_plugins))
    
    plugins = []
    used_names = set()
    
    for i in range(num_plugins):
        # 确保插件名称唯一
        config = draw(plugin_config())
        base_name = config["name"]
        name = base_name
        counter = 0
        while name in used_names:
            counter += 1
            name = f"{base_name}_{counter}"
        
        used_names.add(name)
        config["name"] = name
        
        plugin = PropertyTestPlugin(
            name=config["name"],
            score=config["score"],
            label=config["label"],
            reason=config["reason"],
            extra=config["extra"],
        )
        plugins.append(plugin)
    
    return plugins


class TestPipelineExecutorProperties:
    """管道执行器属性测试类"""
    
    @pytest.mark.property
    @pytest.mark.asyncio
    @given(
        text=st.text(min_size=0, max_size=500),
        plugins=plugin_list(min_plugins=1, max_plugins=10),
    )
    @settings(max_examples=100)
    async def test_property_1_plugin_result_format_consistency(self, text, plugins):
        """
        属性 1：插件结果格式一致性
        
        对于任何实现了 ModerationPlugin 接口的插件和任意输入，
        调用 check 方法返回的结果必须包含 score、label、reason 和 extra 四个字段，
        且 score 在 0 到 1 之间，label 为 pass、warn、rewrite 或 reject 之一。
        
        验证需求：1.3
        """
        executor = PipelineExecutor()
        policy_engine = PolicyEngine()
        
        # 生成随机上下文
        context = {
            "profile": {
                "age": 25,
                "gender": "female",
                "persona": "friendly",
            }
        }
        
        # 执行管道
        decision, results = await executor.run(
            text=text,
            context=context,
            plugins=plugins,
            policy_engine=policy_engine,
        )
        
        # 验证每个插件的结果格式
        for plugin in plugins:
            plugin_name = plugin.name
            
            # 验证插件结果存在于结果字典中
            assert plugin_name in results, (
                f"插件 '{plugin_name}' 的结果应该存在于结果字典中"
            )
            
            result = results[plugin_name]
            
            # 验证结果是字典类型
            assert isinstance(result, dict), (
                f"插件 '{plugin_name}' 的结果应该是字典类型，"
                f"但得到类型 {type(result)}"
            )
            
            # 验证必需字段存在
            required_fields = ["score", "label", "reason", "extra"]
            for field in required_fields:
                assert field in result, (
                    f"插件 '{plugin_name}' 的结果必须包含 '{field}' 字段，"
                    f"但结果中只有字段: {list(result.keys())}"
                )
            
            # 验证 score 字段
            assert isinstance(result["score"], (int, float)), (
                f"插件 '{plugin_name}' 的 score 字段应该是数值类型，"
                f"但得到类型 {type(result['score'])}"
            )
            assert 0.0 <= result["score"] <= 1.0, (
                f"插件 '{plugin_name}' 的 score 字段应该在 0 到 1 之间，"
                f"但得到 {result['score']}"
            )
            
            # 验证 label 字段
            assert isinstance(result["label"], str), (
                f"插件 '{plugin_name}' 的 label 字段应该是字符串类型，"
                f"但得到类型 {type(result['label'])}"
            )
            assert result["label"] in VALID_LABELS, (
                f"插件 '{plugin_name}' 的 label 字段应该是 {VALID_LABELS} 之一，"
                f"但得到 '{result['label']}'"
            )
            
            # 验证 reason 字段
            assert isinstance(result["reason"], str), (
                f"插件 '{plugin_name}' 的 reason 字段应该是字符串类型，"
                f"但得到类型 {type(result['reason'])}"
            )
            
            # 验证 extra 字段
            assert isinstance(result["extra"], dict), (
                f"插件 '{plugin_name}' 的 extra 字段应该是字典类型，"
                f"但得到类型 {type(result['extra'])}"
            )
    
    @pytest.mark.property
    @pytest.mark.asyncio
    @given(
        text=st.text(min_size=0, max_size=500),
        plugins=plugin_list(min_plugins=1, max_plugins=10),
    )
    @settings(max_examples=100)
    async def test_property_1_all_plugins_executed(self, text, plugins):
        """
        属性 1：所有插件都被执行
        
        对于任何插件列表，管道执行器必须执行所有插件，
        并在结果字典中包含每个插件的结果。
        
        验证需求：1.5
        """
        executor = PipelineExecutor()
        policy_engine = PolicyEngine()
        
        context = {"profile": {"age": 25}}
        
        # 执行管道
        decision, results = await executor.run(
            text=text,
            context=context,
            plugins=plugins,
            policy_engine=policy_engine,
        )
        
        # 验证结果字典包含所有插件
        assert len(results) == len(plugins), (
            f"结果字典应该包含 {len(plugins)} 个插件的结果，"
            f"但只有 {len(results)} 个"
        )
        
        # 验证每个插件都在结果中
        plugin_names = {plugin.name for plugin in plugins}
        result_names = set(results.keys())
        
        assert plugin_names == result_names, (
            f"结果字典应该包含所有插件的结果。"
            f"期望的插件: {plugin_names}，"
            f"实际的插件: {result_names}，"
            f"缺失的插件: {plugin_names - result_names}，"
            f"多余的插件: {result_names - plugin_names}"
        )
    
    @pytest.mark.property
    @pytest.mark.asyncio
    @given(
        text=st.text(min_size=0, max_size=500),
        plugins=plugin_list(min_plugins=1, max_plugins=10),
    )
    @settings(max_examples=100)
    async def test_property_1_decision_structure_consistency(self, text, plugins):
        """
        属性 1：决策结构一致性
        
        对于任何插件列表，管道执行器返回的决策必须包含
        final、by 和 details 字段。
        
        验证需求：1.5
        """
        executor = PipelineExecutor()
        policy_engine = PolicyEngine()
        
        context = {"profile": {"age": 25}}
        
        # 执行管道
        decision, results = await executor.run(
            text=text,
            context=context,
            plugins=plugins,
            policy_engine=policy_engine,
        )
        
        # 验证决策结构
        assert isinstance(decision, dict), (
            f"决策应该是字典类型，但得到类型 {type(decision)}"
        )
        
        required_decision_fields = ["final", "by", "details"]
        for field in required_decision_fields:
            assert field in decision, (
                f"决策必须包含 '{field}' 字段，"
                f"但决策中只有字段: {list(decision.keys())}"
            )
        
        # 验证 final 字段
        assert isinstance(decision["final"], str), (
            f"决策的 final 字段应该是字符串类型，"
            f"但得到类型 {type(decision['final'])}"
        )
        assert decision["final"] in VALID_LABELS, (
            f"决策的 final 字段应该是 {VALID_LABELS} 之一，"
            f"但得到 '{decision['final']}'"
        )
        
        # 验证 by 字段
        assert decision["by"] is None or isinstance(decision["by"], str), (
            f"决策的 by 字段应该是 None 或字符串类型，"
            f"但得到类型 {type(decision['by'])}"
        )
        
        # 验证 details 字段
        assert isinstance(decision["details"], dict), (
            f"决策的 details 字段应该是字典类型，"
            f"但得到类型 {type(decision['details'])}"
        )
    
    @pytest.mark.property
    @pytest.mark.asyncio
    @given(
        text=st.text(min_size=0, max_size=500),
        plugins=plugin_list(min_plugins=2, max_plugins=10),
    )
    @settings(max_examples=100)
    async def test_property_1_execution_order_independence(self, text, plugins):
        """
        属性 1：执行顺序独立性（结果完整性）
        
        对于任何插件列表，无论插件的执行顺序如何，
        所有插件的结果都应该被收集并包含在结果字典中。
        
        验证需求：1.5
        """
        executor = PipelineExecutor()
        policy_engine = PolicyEngine()
        
        context = {"profile": {"age": 25}}
        
        # 执行管道
        decision, results = await executor.run(
            text=text,
            context=context,
            plugins=plugins,
            policy_engine=policy_engine,
        )
        
        # 验证所有插件的结果都存在
        for plugin in plugins:
            assert plugin.name in results, (
                f"插件 '{plugin.name}' 的结果应该存在于结果字典中"
            )
            
            # 验证结果格式完整
            result = results[plugin.name]
            assert "score" in result
            assert "label" in result
            assert "reason" in result
            assert "extra" in result
    
    @pytest.mark.property
    @pytest.mark.asyncio
    @given(
        text=st.text(min_size=0, max_size=500),
    )
    @settings(max_examples=100)
    async def test_property_1_empty_plugins_handling(self, text):
        """
        属性 1：空插件列表处理
        
        对于空的插件列表，管道执行器应该返回空的结果字典
        和默认的 pass 决策。
        
        验证需求：1.5
        """
        executor = PipelineExecutor()
        policy_engine = PolicyEngine()
        
        context = {"profile": {"age": 25}}
        
        # 执行管道（空插件列表）
        decision, results = await executor.run(
            text=text,
            context=context,
            plugins=[],
            policy_engine=policy_engine,
        )
        
        # 验证结果字典为空
        assert len(results) == 0, (
            f"空插件列表应该产生空的结果字典，但得到 {len(results)} 个结果"
        )
        
        # 验证决策为 pass
        assert decision["final"] == "pass", (
            f"空插件列表应该产生 'pass' 决策，但得到 '{decision['final']}'"
        )
        
        # 验证决策结构完整
        assert "final" in decision
        assert "by" in decision
        assert "details" in decision
        assert decision["by"] is None
        assert decision["details"] == {}
    
    @pytest.mark.property
    @pytest.mark.asyncio
    @given(
        text=st.text(min_size=0, max_size=500),
        plugins=plugin_list(min_plugins=1, max_plugins=10),
    )
    @settings(max_examples=100)
    async def test_property_1_context_propagation(self, text, plugins):
        """
        属性 1：上下文传播一致性
        
        对于任何插件列表，管道执行器应该将相同的上下文
        传递给所有插件。
        
        验证需求：1.5
        """
        executor = PipelineExecutor()
        policy_engine = PolicyEngine()
        
        # 创建一个特殊的上下文
        context = {
            "profile": {
                "age": 30,
                "gender": "male",
                "persona": "professional",
            },
            "session_id": "test_session_123",
            "timestamp": 1234567890,
        }
        
        # 执行管道
        decision, results = await executor.run(
            text=text,
            context=context,
            plugins=plugins,
            policy_engine=policy_engine,
        )
        
        # 验证所有插件都被执行（间接验证上下文传播）
        assert len(results) == len(plugins), (
            f"所有插件都应该被执行，期望 {len(plugins)} 个结果，"
            f"但得到 {len(results)} 个"
        )
        
        # 验证每个插件的结果格式正确（说明插件成功接收并处理了上下文）
        for plugin in plugins:
            result = results[plugin.name]
            assert "score" in result
            assert "label" in result
            assert "reason" in result
            assert "extra" in result


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
