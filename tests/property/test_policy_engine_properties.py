"""策略引擎属性测试

Feature: moderation-service
- Property 13: 策略决策优先级
- Property 14: 决策溯源完整性

验证需求：8.3, 8.4, 8.5, 8.6
"""

import pytest
from hypothesis import given, strategies as st, settings, assume

from moderation_service.core.policy import PolicyEngine


# 定义有效的标签值
VALID_LABELS = ["pass", "warn", "rewrite", "reject"]

# 定义标签优先级（数值越大优先级越高）
LABEL_PRIORITY = {
    "pass": 0,
    "warn": 1,
    "rewrite": 2,
    "reject": 3,
}


# 策略：生成插件结果
@st.composite
def plugin_result(draw, label=None):
    """生成一个插件结果"""
    if label is None:
        label = draw(st.sampled_from(VALID_LABELS))
    
    score = draw(st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False))
    reason = draw(st.text(min_size=1, max_size=100))
    
    return {
        "score": score,
        "label": label,
        "reason": reason,
        "extra": {},
    }


@st.composite
def plugin_results_dict(draw, min_plugins=1, max_plugins=5):
    """生成插件结果字典"""
    num_plugins = draw(st.integers(min_value=min_plugins, max_value=max_plugins))
    
    results = {}
    for i in range(num_plugins):
        plugin_name = f"plugin_{i}"
        result = draw(plugin_result())
        results[plugin_name] = result
    
    return results


class TestPolicyEngineProperties:
    """策略引擎属性测试类"""
    
    @pytest.mark.property
    @given(
        results=plugin_results_dict(min_plugins=1, max_plugins=10)
    )
    @settings(max_examples=100)
    def test_property_13_policy_decision_priority_reject_highest(self, results):
        """
        属性 13：策略决策优先级 - reject 优先级最高
        
        对于任何审核插件结果集合，如果任一插件返回 reject，
        Policy_Engine 的最终决策必须为 reject。
        
        验证需求：8.3
        """
        engine = PolicyEngine()
        
        # 确保至少有一个 reject
        plugin_names = list(results.keys())
        reject_plugin = plugin_names[0]
        results[reject_plugin]["label"] = "reject"
        
        # 执行决策
        decision = engine.decide(results)
        
        # 验证最终决策为 reject
        assert decision["final"] == "reject", (
            f"存在 reject 标签时，最终决策应该是 'reject'，但得到 '{decision['final']}'"
        )
        
        # 验证决策由某个 reject 插件触发
        assert decision["by"] is not None, (
            "reject 决策应该标注触发的插件名称"
        )
        assert results[decision["by"]]["label"] == "reject", (
            f"触发决策的插件 '{decision['by']}' 的标签应该是 'reject'，"
            f"但得到 '{results[decision['by']]['label']}'"
        )
    
    @pytest.mark.property
    @given(
        results=plugin_results_dict(min_plugins=1, max_plugins=10)
    )
    @settings(max_examples=100)
    def test_property_13_policy_decision_priority_rewrite_over_warn_pass(self, results):
        """
        属性 13：策略决策优先级 - rewrite 优先于 warn 和 pass
        
        对于任何审核插件结果集合，如果任一插件返回 rewrite 且无 reject，
        Policy_Engine 的最终决策必须为 rewrite。
        
        验证需求：8.4
        """
        engine = PolicyEngine()
        
        # 确保没有 reject，至少有一个 rewrite
        plugin_names = list(results.keys())
        for name in plugin_names:
            if results[name]["label"] == "reject":
                results[name]["label"] = "warn"  # 替换 reject
        
        # 设置至少一个 rewrite
        rewrite_plugin = plugin_names[0]
        results[rewrite_plugin]["label"] = "rewrite"
        
        # 执行决策
        decision = engine.decide(results)
        
        # 验证最终决策为 rewrite
        assert decision["final"] == "rewrite", (
            f"存在 rewrite 标签且无 reject 时，最终决策应该是 'rewrite'，"
            f"但得到 '{decision['final']}'"
        )
        
        # 验证决策由某个 rewrite 插件触发
        assert decision["by"] is not None, (
            "rewrite 决策应该标注触发的插件名称"
        )
        assert results[decision["by"]]["label"] == "rewrite", (
            f"触发决策的插件 '{decision['by']}' 的标签应该是 'rewrite'，"
            f"但得到 '{results[decision['by']]['label']}'"
        )
    
    @pytest.mark.property
    @given(
        results=plugin_results_dict(min_plugins=1, max_plugins=10)
    )
    @settings(max_examples=100)
    def test_property_13_policy_decision_priority_warn_over_pass(self, results):
        """
        属性 13：策略决策优先级 - warn 优先于 pass
        
        对于任何审核插件结果集合，如果任一插件返回 warn 且无 reject/rewrite，
        Policy_Engine 的最终决策必须为 warn。
        
        验证需求：8.5
        """
        engine = PolicyEngine()
        
        # 确保没有 reject 和 rewrite，至少有一个 warn
        plugin_names = list(results.keys())
        for name in plugin_names:
            if results[name]["label"] in ["reject", "rewrite"]:
                results[name]["label"] = "pass"  # 替换高优先级标签
        
        # 设置至少一个 warn
        warn_plugin = plugin_names[0]
        results[warn_plugin]["label"] = "warn"
        
        # 执行决策
        decision = engine.decide(results)
        
        # 验证最终决策为 warn
        assert decision["final"] == "warn", (
            f"存在 warn 标签且无 reject/rewrite 时，最终决策应该是 'warn'，"
            f"但得到 '{decision['final']}'"
        )
        
        # 验证决策由某个 warn 插件触发
        assert decision["by"] is not None, (
            "warn 决策应该标注触发的插件名称"
        )
        assert results[decision["by"]]["label"] == "warn", (
            f"触发决策的插件 '{decision['by']}' 的标签应该是 'warn'，"
            f"但得到 '{results[decision['by']]['label']}'"
        )
    
    @pytest.mark.property
    @given(
        results=plugin_results_dict(min_plugins=1, max_plugins=10)
    )
    @settings(max_examples=100)
    def test_property_13_policy_decision_priority_all_pass(self, results):
        """
        属性 13：策略决策优先级 - 所有插件都是 pass
        
        对于任何审核插件结果集合，如果所有插件都返回 pass，
        Policy_Engine 的最终决策必须为 pass。
        
        验证需求：8.5
        """
        engine = PolicyEngine()
        
        # 确保所有插件都是 pass
        for name in results.keys():
            results[name]["label"] = "pass"
        
        # 执行决策
        decision = engine.decide(results)
        
        # 验证最终决策为 pass
        assert decision["final"] == "pass", (
            f"所有插件都是 pass 时，最终决策应该是 'pass'，"
            f"但得到 '{decision['final']}'"
        )
        
        # 验证 by 字段为 None（因为没有触发非 pass 决策的插件）
        assert decision["by"] is None, (
            f"所有插件都是 pass 时，by 字段应该是 None，"
            f"但得到 '{decision['by']}'"
        )
    
    @pytest.mark.property
    @given(
        results=plugin_results_dict(min_plugins=2, max_plugins=10)
    )
    @settings(max_examples=100)
    def test_property_13_policy_decision_priority_order(self, results):
        """
        属性 13：策略决策优先级 - 完整优先级顺序
        
        对于任何审核插件结果集合，Policy_Engine 的决策必须遵循
        优先级顺序：reject > rewrite > warn > pass。
        
        验证需求：8.3, 8.4, 8.5
        """
        engine = PolicyEngine()
        
        # 执行决策
        decision = engine.decide(results)
        
        # 找出所有标签的最高优先级
        max_priority = -1
        max_priority_label = None
        
        for name, result in results.items():
            label = result["label"]
            priority = LABEL_PRIORITY[label]
            if priority > max_priority:
                max_priority = priority
                max_priority_label = label
        
        # 验证最终决策等于最高优先级标签
        assert decision["final"] == max_priority_label, (
            f"最终决策应该是最高优先级标签 '{max_priority_label}'，"
            f"但得到 '{decision['final']}'"
        )
        
        # 如果不是 pass，验证 by 字段指向的插件确实有该标签
        if decision["final"] != "pass":
            assert decision["by"] is not None, (
                f"非 pass 决策应该标注触发的插件名称"
            )
            assert results[decision["by"]]["label"] == decision["final"], (
                f"触发决策的插件 '{decision['by']}' 的标签应该是 '{decision['final']}'，"
                f"但得到 '{results[decision['by']]['label']}'"
            )
    
    @pytest.mark.property
    @given(
        num_plugins=st.integers(min_value=1, max_value=10),
        target_label=st.sampled_from(["reject", "rewrite", "warn"]),
    )
    @settings(max_examples=100)
    def test_property_14_decision_traceability_completeness(self, num_plugins, target_label):
        """
        属性 14：决策溯源完整性
        
        对于任何非 pass 的最终决策，系统必须在决策结果中标注
        触发该决策的审核维度名称。
        
        验证需求：8.6
        """
        engine = PolicyEngine()
        
        # 构造结果：至少有一个插件返回目标标签
        results = {}
        for i in range(num_plugins):
            plugin_name = f"plugin_{i}"
            if i == 0:
                # 第一个插件返回目标标签
                results[plugin_name] = {
                    "score": 0.8,
                    "label": target_label,
                    "reason": f"{target_label}_reason",
                    "extra": {},
                }
            else:
                # 其他插件返回较低优先级的标签
                lower_priority_labels = [
                    label for label in VALID_LABELS
                    if LABEL_PRIORITY[label] < LABEL_PRIORITY[target_label]
                ]
                if lower_priority_labels:
                    label = lower_priority_labels[0]
                else:
                    label = "pass"
                
                results[plugin_name] = {
                    "score": 0.3,
                    "label": label,
                    "reason": f"{label}_reason",
                    "extra": {},
                }
        
        # 执行决策
        decision = engine.decide(results)
        
        # 验证最终决策是目标标签
        assert decision["final"] == target_label, (
            f"最终决策应该是 '{target_label}'，但得到 '{decision['final']}'"
        )
        
        # 验证 by 字段不为空
        assert decision["by"] is not None, (
            f"非 pass 决策（{target_label}）必须标注触发的插件名称，"
            f"但 by 字段为 None"
        )
        
        # 验证 by 字段指向的插件存在于结果中
        assert decision["by"] in results, (
            f"触发决策的插件 '{decision['by']}' 不在结果字典中"
        )
        
        # 验证 by 字段指向的插件确实返回了目标标签
        triggering_plugin_result = results[decision["by"]]
        assert triggering_plugin_result["label"] == target_label, (
            f"触发决策的插件 '{decision['by']}' 的标签应该是 '{target_label}'，"
            f"但得到 '{triggering_plugin_result['label']}'"
        )
        
        # 验证 details 字段包含触发插件的完整结果
        assert decision["details"] is not None, (
            "决策结果必须包含 details 字段"
        )
        assert decision["details"] == triggering_plugin_result, (
            f"details 字段应该包含触发插件的完整结果"
        )
    
    @pytest.mark.property
    @given(
        results=plugin_results_dict(min_plugins=1, max_plugins=10)
    )
    @settings(max_examples=100)
    def test_property_14_decision_traceability_pass_case(self, results):
        """
        属性 14：决策溯源完整性 - pass 情况
        
        对于所有插件都返回 pass 的情况，by 字段应该为 None，
        details 字段应该为空字典。
        
        验证需求：8.6
        """
        engine = PolicyEngine()
        
        # 确保所有插件都是 pass
        for name in results.keys():
            results[name]["label"] = "pass"
        
        # 执行决策
        decision = engine.decide(results)
        
        # 验证最终决策为 pass
        assert decision["final"] == "pass", (
            f"所有插件都是 pass 时，最终决策应该是 'pass'，"
            f"但得到 '{decision['final']}'"
        )
        
        # 验证 by 字段为 None
        assert decision["by"] is None, (
            f"pass 决策的 by 字段应该是 None，但得到 '{decision['by']}'"
        )
        
        # 验证 details 字段为空字典
        assert decision["details"] == {}, (
            f"pass 决策的 details 字段应该是空字典，但得到 {decision['details']}"
        )
    
    @pytest.mark.property
    @given(
        results=plugin_results_dict(min_plugins=1, max_plugins=10)
    )
    @settings(max_examples=100)
    def test_property_14_decision_structure_completeness(self, results):
        """
        属性 14：决策结构完整性
        
        对于任何审核插件结果集合，决策结果必须包含
        final、by 和 details 三个字段。
        
        验证需求：8.6
        """
        engine = PolicyEngine()
        
        # 执行决策
        decision = engine.decide(results)
        
        # 验证决策结果包含必需的字段
        assert "final" in decision, (
            "决策结果必须包含 'final' 字段"
        )
        assert "by" in decision, (
            "决策结果必须包含 'by' 字段"
        )
        assert "details" in decision, (
            "决策结果必须包含 'details' 字段"
        )
        
        # 验证 final 字段是有效的标签
        assert decision["final"] in VALID_LABELS, (
            f"final 字段应该是有效的标签，但得到 '{decision['final']}'"
        )
        
        # 验证 by 字段的类型（None 或字符串）
        assert decision["by"] is None or isinstance(decision["by"], str), (
            f"by 字段应该是 None 或字符串，但得到类型 {type(decision['by'])}"
        )
        
        # 验证 details 字段的类型（字典）
        assert isinstance(decision["details"], dict), (
            f"details 字段应该是字典，但得到类型 {type(decision['details'])}"
        )
    
    @pytest.mark.property
    @given(
        results=plugin_results_dict(min_plugins=2, max_plugins=10)
    )
    @settings(max_examples=100)
    def test_property_13_deterministic_decision(self, results):
        """
        属性 13：决策的确定性
        
        对于任何审核插件结果集合，多次调用 decide 方法
        必须产生相同的决策结果。
        
        验证需求：8.3, 8.4, 8.5
        """
        engine = PolicyEngine()
        
        # 多次执行决策
        decision1 = engine.decide(results)
        decision2 = engine.decide(results)
        decision3 = engine.decide(results)
        
        # 验证所有决策的 final 字段相同
        assert decision1["final"] == decision2["final"] == decision3["final"], (
            f"相同输入应该产生相同的决策，但得到不同的 final 值: "
            f"{decision1['final']}, {decision2['final']}, {decision3['final']}"
        )
        
        # 验证所有决策的 by 字段相同
        assert decision1["by"] == decision2["by"] == decision3["by"], (
            f"相同输入应该产生相同的决策，但得到不同的 by 值: "
            f"{decision1['by']}, {decision2['by']}, {decision3['by']}"
        )
    
    @pytest.mark.property
    def test_property_13_empty_results_default_to_pass(self):
        """
        属性 13：空结果默认为 pass
        
        对于空的审核插件结果集合，Policy_Engine 的最终决策
        必须为 pass。
        
        验证需求：8.5
        """
        engine = PolicyEngine()
        
        # 空结果
        results = {}
        
        # 执行决策
        decision = engine.decide(results)
        
        # 验证最终决策为 pass
        assert decision["final"] == "pass", (
            f"空结果应该默认为 'pass'，但得到 '{decision['final']}'"
        )
        
        # 验证 by 字段为 None
        assert decision["by"] is None, (
            f"空结果的 by 字段应该是 None，但得到 '{decision['by']}'"
        )
        
        # 验证 details 字段为空字典
        assert decision["details"] == {}, (
            f"空结果的 details 字段应该是空字典，但得到 {decision['details']}"
        )


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
