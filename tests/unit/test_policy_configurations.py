"""策略配置测试

测试不同策略配置的行为

验证需求：8.2, 8.7
"""

import pytest
from moderation_service.core.policy import PolicyEngine


class TestPolicyConfigurations:
    """策略配置测试类"""

    def test_default_policy_initialization(self):
        """测试默认策略初始化"""
        engine = PolicyEngine()
        assert engine.policy_name == "default"

    def test_custom_policy_name_initialization(self):
        """测试自定义策略名称初始化"""
        engine = PolicyEngine(policy_name="strict")
        assert engine.policy_name == "strict"

        engine_permissive = PolicyEngine(policy_name="permissive")
        assert engine_permissive.policy_name == "permissive"

        engine_custom = PolicyEngine(policy_name="custom_policy_v1")
        assert engine_custom.policy_name == "custom_policy_v1"

    def test_default_policy_behavior(self):
        """测试默认策略的行为（标准优先级）"""
        engine = PolicyEngine(policy_name="default")

        # 测试 reject 优先级最高
        results = {
            "intimacy": {"score": 0.8, "label": "rewrite", "reason": "test", "extra": {}},
            "safety": {"score": 0.95, "label": "reject", "reason": "test", "extra": {}},
        }
        decision = engine.decide(results)
        assert decision["final"] == "reject"
        assert decision["by"] == "safety"

        # 测试 rewrite 优先于 warn
        results = {
            "intimacy": {"score": 0.6, "label": "warn", "reason": "test", "extra": {}},
            "safety": {"score": 0.8, "label": "rewrite", "reason": "test", "extra": {}},
        }
        decision = engine.decide(results)
        assert decision["final"] == "rewrite"
        assert decision["by"] == "safety"

        # 测试 warn 优先于 pass
        results = {
            "intimacy": {"score": 0.6, "label": "warn", "reason": "test", "extra": {}},
            "safety": {"score": 0.2, "label": "pass", "reason": "test", "extra": {}},
        }
        decision = engine.decide(results)
        assert decision["final"] == "warn"
        assert decision["by"] == "intimacy"

        # 测试所有 pass
        results = {
            "intimacy": {"score": 0.3, "label": "pass", "reason": "test", "extra": {}},
            "safety": {"score": 0.2, "label": "pass", "reason": "test", "extra": {}},
        }
        decision = engine.decide(results)
        assert decision["final"] == "pass"
        assert decision["by"] is None

    def test_strict_policy_name(self):
        """测试严格策略名称（当前实现与 default 相同）"""
        engine = PolicyEngine(policy_name="strict")

        # 严格策略应该遵循相同的优先级规则
        results = {
            "intimacy": {"score": 0.8, "label": "rewrite", "reason": "test", "extra": {}},
            "safety": {"score": 0.95, "label": "reject", "reason": "test", "extra": {}},
        }
        decision = engine.decide(results)
        assert decision["final"] == "reject"

    def test_permissive_policy_name(self):
        """测试宽松策略名称（当前实现与 default 相同）"""
        engine = PolicyEngine(policy_name="permissive")

        # 宽松策略应该遵循相同的优先级规则
        results = {
            "intimacy": {"score": 0.6, "label": "warn", "reason": "test", "extra": {}},
            "safety": {"score": 0.2, "label": "pass", "reason": "test", "extra": {}},
        }
        decision = engine.decide(results)
        assert decision["final"] == "warn"

    def test_policy_name_preserved_in_engine(self):
        """测试策略名称在引擎中被正确保存"""
        policy_names = ["default", "strict", "permissive", "custom_v1", "test_policy"]

        for policy_name in policy_names:
            engine = PolicyEngine(policy_name=policy_name)
            assert engine.policy_name == policy_name

    def test_different_policies_same_results(self):
        """测试不同策略名称对相同输入产生相同结果（当前实现）"""
        results = {
            "intimacy": {"score": 0.8, "label": "rewrite", "reason": "test", "extra": {}},
            "safety": {"score": 0.3, "label": "pass", "reason": "test", "extra": {}},
        }

        # 当前所有策略应该产生相同的决策
        engine_default = PolicyEngine(policy_name="default")
        engine_strict = PolicyEngine(policy_name="strict")
        engine_permissive = PolicyEngine(policy_name="permissive")

        decision_default = engine_default.decide(results)
        decision_strict = engine_strict.decide(results)
        decision_permissive = engine_permissive.decide(results)

        assert decision_default["final"] == decision_strict["final"] == decision_permissive["final"]
        assert decision_default["by"] == decision_strict["by"] == decision_permissive["by"]

    def test_policy_configuration_with_single_plugin(self):
        """测试单个插件的策略配置"""
        engine = PolicyEngine(policy_name="default")

        # 单个插件返回 reject
        results = {
            "intimacy": {"score": 0.95, "label": "reject", "reason": "test", "extra": {}},
        }
        decision = engine.decide(results)
        assert decision["final"] == "reject"
        assert decision["by"] == "intimacy"

        # 单个插件返回 pass
        results = {
            "intimacy": {"score": 0.2, "label": "pass", "reason": "test", "extra": {}},
        }
        decision = engine.decide(results)
        assert decision["final"] == "pass"
        assert decision["by"] is None

    def test_policy_configuration_with_multiple_plugins(self):
        """测试多个插件的策略配置"""
        engine = PolicyEngine(policy_name="default")

        # 三个插件：reject, rewrite, warn
        results = {
            "intimacy": {"score": 0.8, "label": "rewrite", "reason": "test", "extra": {}},
            "safety": {"score": 0.95, "label": "reject", "reason": "test", "extra": {}},
            "anthro": {"score": 0.6, "label": "warn", "reason": "test", "extra": {}},
        }
        decision = engine.decide(results)
        assert decision["final"] == "reject"
        assert decision["by"] == "safety"

        # 三个插件：rewrite, warn, pass
        results = {
            "intimacy": {"score": 0.8, "label": "rewrite", "reason": "test", "extra": {}},
            "safety": {"score": 0.3, "label": "pass", "reason": "test", "extra": {}},
            "anthro": {"score": 0.6, "label": "warn", "reason": "test", "extra": {}},
        }
        decision = engine.decide(results)
        assert decision["final"] == "rewrite"
        assert decision["by"] == "intimacy"

    def test_policy_configuration_with_empty_results(self):
        """测试空结果的策略配置"""
        engine = PolicyEngine(policy_name="default")

        results = {}
        decision = engine.decide(results)

        assert decision["final"] == "pass"
        assert decision["by"] is None
        assert decision["details"] == {}

    def test_policy_configuration_consistency(self):
        """测试策略配置的一致性"""
        results = {
            "intimacy": {"score": 0.7, "label": "warn", "reason": "test", "extra": {}},
            "safety": {"score": 0.4, "label": "pass", "reason": "test", "extra": {}},
        }

        # 同一策略多次调用应该产生相同结果
        engine = PolicyEngine(policy_name="default")
        decision1 = engine.decide(results)
        decision2 = engine.decide(results)
        decision3 = engine.decide(results)

        assert decision1["final"] == decision2["final"] == decision3["final"]
        assert decision1["by"] == decision2["by"] == decision3["by"]

    def test_policy_configuration_with_all_labels(self):
        """测试策略配置处理所有标签类型"""
        engine = PolicyEngine(policy_name="default")

        # 测试每种标签
        for label in ["pass", "warn", "rewrite", "reject"]:
            results = {
                "test_plugin": {"score": 0.5, "label": label, "reason": "test", "extra": {}},
            }
            decision = engine.decide(results)
            assert decision["final"] == label

            if label == "pass":
                assert decision["by"] is None
            else:
                assert decision["by"] == "test_plugin"

    def test_policy_configuration_priority_order(self):
        """测试策略配置的优先级顺序"""
        engine = PolicyEngine(policy_name="default")

        # 测试所有可能的优先级组合
        priority_tests = [
            # (labels, expected_final)
            (["reject"], "reject"),
            (["rewrite"], "rewrite"),
            (["warn"], "warn"),
            (["pass"], "pass"),
            (["reject", "rewrite"], "reject"),
            (["reject", "warn"], "reject"),
            (["reject", "pass"], "reject"),
            (["rewrite", "warn"], "rewrite"),
            (["rewrite", "pass"], "rewrite"),
            (["warn", "pass"], "warn"),
            (["reject", "rewrite", "warn"], "reject"),
            (["reject", "rewrite", "pass"], "reject"),
            (["reject", "warn", "pass"], "reject"),
            (["rewrite", "warn", "pass"], "rewrite"),
            (["reject", "rewrite", "warn", "pass"], "reject"),
        ]

        for labels, expected_final in priority_tests:
            results = {}
            for i, label in enumerate(labels):
                results[f"plugin_{i}"] = {
                    "score": 0.5,
                    "label": label,
                    "reason": f"{label}_reason",
                    "extra": {},
                }

            decision = engine.decide(results)
            assert decision["final"] == expected_final, (
                f"对于标签 {labels}，期望最终决策为 '{expected_final}'，"
                f"但得到 '{decision['final']}'"
            )

    def test_policy_configuration_with_custom_names(self):
        """测试自定义策略名称的配置"""
        custom_names = [
            "production_v1",
            "staging_v2",
            "test_environment",
            "strict_mode_2024",
            "permissive_beta",
        ]

        for policy_name in custom_names:
            engine = PolicyEngine(policy_name=policy_name)
            assert engine.policy_name == policy_name

            # 验证基本功能仍然工作
            results = {
                "test": {"score": 0.8, "label": "rewrite", "reason": "test", "extra": {}},
            }
            decision = engine.decide(results)
            assert decision["final"] == "rewrite"
            assert decision["by"] == "test"

    def test_policy_configuration_details_field(self):
        """测试策略配置中 details 字段的正确性"""
        engine = PolicyEngine(policy_name="default")

        # 测试非 pass 决策的 details 字段
        for label in ["warn", "rewrite", "reject"]:
            results = {
                "test_plugin": {
                    "score": 0.7,
                    "label": label,
                    "reason": f"{label}_reason",
                    "extra": {"key": "value"},
                },
            }
            decision = engine.decide(results)

            assert decision["details"] == results["test_plugin"]
            assert decision["details"]["label"] == label
            assert decision["details"]["score"] == 0.7
            assert decision["details"]["reason"] == f"{label}_reason"
            assert decision["details"]["extra"] == {"key": "value"}

        # 测试 pass 决策的 details 字段
        results = {
            "test_plugin": {"score": 0.3, "label": "pass", "reason": "pass_reason", "extra": {}},
        }
        decision = engine.decide(results)
        assert decision["details"] == {}

    def test_policy_configuration_with_mixed_scores(self):
        """测试策略配置处理不同评分的情况"""
        engine = PolicyEngine(policy_name="default")

        # 不同评分但相同标签
        results = {
            "plugin_1": {"score": 0.9, "label": "warn", "reason": "test", "extra": {}},
            "plugin_2": {"score": 0.6, "label": "warn", "reason": "test", "extra": {}},
            "plugin_3": {"score": 0.5, "label": "pass", "reason": "test", "extra": {}},
        }
        decision = engine.decide(results)
        assert decision["final"] == "warn"
        # 应该返回第一个 warn 插件
        assert decision["by"] in ["plugin_1", "plugin_2"]

    def test_policy_configuration_robustness(self):
        """测试策略配置的健壮性"""
        engine = PolicyEngine(policy_name="default")

        # 测试包含额外字段的结果
        results = {
            "test": {
                "score": 0.7,
                "label": "warn",
                "reason": "test",
                "extra": {"additional": "data"},
                "unexpected_field": "should_be_ignored",
            },
        }
        decision = engine.decide(results)
        assert decision["final"] == "warn"
        assert decision["by"] == "test"

    def test_policy_name_case_sensitivity(self):
        """测试策略名称的大小写敏感性"""
        # 策略名称应该保持原样
        engine_lower = PolicyEngine(policy_name="default")
        engine_upper = PolicyEngine(policy_name="DEFAULT")
        engine_mixed = PolicyEngine(policy_name="Default")

        assert engine_lower.policy_name == "default"
        assert engine_upper.policy_name == "DEFAULT"
        assert engine_mixed.policy_name == "Default"

    def test_policy_configuration_with_special_characters(self):
        """测试包含特殊字符的策略名称"""
        special_names = [
            "policy-v1",
            "policy_v2",
            "policy.v3",
            "policy:v4",
            "policy@v5",
        ]

        for policy_name in special_names:
            engine = PolicyEngine(policy_name=policy_name)
            assert engine.policy_name == policy_name

            # 验证基本功能
            results = {
                "test": {"score": 0.5, "label": "pass", "reason": "test", "extra": {}},
            }
            decision = engine.decide(results)
            assert decision["final"] == "pass"


class TestPolicyConfigurationEdgeCases:
    """策略配置边界情况测试"""

    def test_policy_with_very_long_name(self):
        """测试非常长的策略名称"""
        long_name = "a" * 1000
        engine = PolicyEngine(policy_name=long_name)
        assert engine.policy_name == long_name

    def test_policy_with_empty_string_name(self):
        """测试空字符串策略名称"""
        engine = PolicyEngine(policy_name="")
        assert engine.policy_name == ""

    def test_policy_with_unicode_name(self):
        """测试包含 Unicode 字符的策略名称"""
        unicode_names = [
            "策略_v1",
            "política_v2",
            "πολιτική_v3",
            "🚀_policy",
        ]

        for policy_name in unicode_names:
            engine = PolicyEngine(policy_name=policy_name)
            assert engine.policy_name == policy_name

    def test_policy_configuration_with_many_plugins(self):
        """测试大量插件的策略配置"""
        engine = PolicyEngine(policy_name="default")

        # 创建 100 个插件结果
        results = {}
        for i in range(100):
            results[f"plugin_{i}"] = {
                "score": 0.3,
                "label": "pass",
                "reason": f"plugin_{i}_reason",
                "extra": {},
            }

        # 设置一个 reject 插件
        results["plugin_50"]["label"] = "reject"
        results["plugin_50"]["score"] = 0.95

        decision = engine.decide(results)
        assert decision["final"] == "reject"
        assert decision["by"] == "plugin_50"

    def test_policy_configuration_with_duplicate_plugin_names(self):
        """测试重复插件名称的策略配置"""
        engine = PolicyEngine(policy_name="default")

        # 字典会自动处理重复键（后者覆盖前者）
        results = {
            "test": {"score": 0.3, "label": "pass", "reason": "first", "extra": {}},
        }
        results["test"] = {"score": 0.8, "label": "reject", "reason": "second", "extra": {}}

        decision = engine.decide(results)
        assert decision["final"] == "reject"
        assert decision["details"]["reason"] == "second"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
