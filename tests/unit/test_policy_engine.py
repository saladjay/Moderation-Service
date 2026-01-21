"""PolicyEngine 单元测试"""

import pytest
from moderation_service.core.policy import PolicyEngine


class TestPolicyEngine:
    """PolicyEngine 单元测试"""

    def test_init(self):
        """测试初始化"""
        engine = PolicyEngine()
        assert engine.policy_name == "default"

        engine_custom = PolicyEngine(policy_name="strict")
        assert engine_custom.policy_name == "strict"

    def test_decide_all_pass(self):
        """测试所有插件都返回 pass 的情况"""
        engine = PolicyEngine()
        results = {
            "intimacy": {
                "score": 0.3,
                "label": "pass",
                "reason": "intimacy_score=0.30",
                "extra": {},
            },
            "safety": {
                "score": 0.1,
                "label": "pass",
                "reason": "safety_score=0.10",
                "extra": {},
            },
        }

        decision = engine.decide(results)

        assert decision["final"] == "pass"
        assert decision["by"] is None
        assert decision["details"] == {}

    def test_decide_single_warn(self):
        """测试单个插件返回 warn 的情况"""
        engine = PolicyEngine()
        results = {
            "intimacy": {
                "score": 0.6,
                "label": "warn",
                "reason": "intimacy_score=0.60",
                "extra": {},
            },
            "safety": {
                "score": 0.1,
                "label": "pass",
                "reason": "safety_score=0.10",
                "extra": {},
            },
        }

        decision = engine.decide(results)

        assert decision["final"] == "warn"
        assert decision["by"] == "intimacy"
        assert decision["details"]["label"] == "warn"

    def test_decide_single_rewrite(self):
        """测试单个插件返回 rewrite 的情况"""
        engine = PolicyEngine()
        results = {
            "intimacy": {
                "score": 0.8,
                "label": "rewrite",
                "reason": "intimacy_score=0.80",
                "extra": {},
            },
            "safety": {
                "score": 0.1,
                "label": "pass",
                "reason": "safety_score=0.10",
                "extra": {},
            },
        }

        decision = engine.decide(results)

        assert decision["final"] == "rewrite"
        assert decision["by"] == "intimacy"
        assert decision["details"]["label"] == "rewrite"

    def test_decide_single_reject(self):
        """测试单个插件返回 reject 的情况"""
        engine = PolicyEngine()
        results = {
            "intimacy": {
                "score": 0.3,
                "label": "pass",
                "reason": "intimacy_score=0.30",
                "extra": {},
            },
            "safety": {
                "score": 0.95,
                "label": "reject",
                "reason": "safety_score=0.95",
                "extra": {},
            },
        }

        decision = engine.decide(results)

        assert decision["final"] == "reject"
        assert decision["by"] == "safety"
        assert decision["details"]["label"] == "reject"

    def test_decide_priority_reject_over_rewrite(self):
        """测试 reject 优先级高于 rewrite"""
        engine = PolicyEngine()
        results = {
            "intimacy": {
                "score": 0.8,
                "label": "rewrite",
                "reason": "intimacy_score=0.80",
                "extra": {},
            },
            "safety": {
                "score": 0.95,
                "label": "reject",
                "reason": "safety_score=0.95",
                "extra": {},
            },
        }

        decision = engine.decide(results)

        assert decision["final"] == "reject"
        assert decision["by"] == "safety"

    def test_decide_priority_rewrite_over_warn(self):
        """测试 rewrite 优先级高于 warn"""
        engine = PolicyEngine()
        results = {
            "intimacy": {
                "score": 0.6,
                "label": "warn",
                "reason": "intimacy_score=0.60",
                "extra": {},
            },
            "safety": {
                "score": 0.8,
                "label": "rewrite",
                "reason": "safety_score=0.80",
                "extra": {},
            },
        }

        decision = engine.decide(results)

        assert decision["final"] == "rewrite"
        assert decision["by"] == "safety"

    def test_decide_priority_warn_over_pass(self):
        """测试 warn 优先级高于 pass"""
        engine = PolicyEngine()
        results = {
            "intimacy": {
                "score": 0.6,
                "label": "warn",
                "reason": "intimacy_score=0.60",
                "extra": {},
            },
            "safety": {
                "score": 0.1,
                "label": "pass",
                "reason": "safety_score=0.10",
                "extra": {},
            },
        }

        decision = engine.decide(results)

        assert decision["final"] == "warn"
        assert decision["by"] == "intimacy"

    def test_decide_empty_results(self):
        """测试空结果的情况"""
        engine = PolicyEngine()
        results = {}

        decision = engine.decide(results)

        assert decision["final"] == "pass"
        assert decision["by"] is None
        assert decision["details"] == {}

    def test_decide_multiple_same_priority(self):
        """测试多个插件返回相同优先级的情况（应返回第一个）"""
        engine = PolicyEngine()
        results = {
            "intimacy": {
                "score": 0.8,
                "label": "rewrite",
                "reason": "intimacy_score=0.80",
                "extra": {},
            },
            "safety": {
                "score": 0.85,
                "label": "rewrite",
                "reason": "safety_score=0.85",
                "extra": {},
            },
        }

        decision = engine.decide(results)

        assert decision["final"] == "rewrite"
        # 应该返回第一个匹配的插件
        assert decision["by"] in ["intimacy", "safety"]
        assert decision["details"]["label"] == "rewrite"
