"""FastAPI 集成测试"""

import pytest
from fastapi.testclient import TestClient

from moderation_service.api import MockThirdPartyAdapter, create_app


@pytest.fixture
def app():
    """创建测试应用"""
    # 使用 Mock 适配器进行测试
    mock_adapter = MockThirdPartyAdapter(default_score=0.5)

    plugin_config = {
        "intimacy": {
            "threshold": 0.6,
            "third_party_adapter": mock_adapter,
        }
    }

    return create_app(
        plugin_config=plugin_config,
        default_policy="default",
        default_dimensions=["intimacy"],
    )


@pytest.fixture
def client(app):
    """创建测试客户端"""
    # 使用 with 语句确保 lifespan 被触发
    with TestClient(app) as client:
        yield client


class TestHealthEndpoint:
    """健康检查端点测试"""

    def test_health_check(self, client):
        """测试健康检查端点"""
        response = client.get("/moderation/health")

        assert response.status_code == 200
        assert response.json() == {"status": "healthy"}


class TestModerationCheckEndpoint:
    """审核端点测试"""

    def test_basic_moderation_check(self, client):
        """测试基本审核请求"""
        request_data = {
            "text": "你好，很高兴认识你",
            "dimensions": ["intimacy"],
            "context": {
                "profile": {
                    "age": 25,
                    "gender": "female",
                    "persona": "温柔体贴",
                    "intimacy_stage": 1,
                },
                "profile_version": "v1.0",
            },
            "policy": "default",
        }

        response = client.post("/moderation/check", json=request_data)

        assert response.status_code == 200

        data = response.json()
        assert "decision" in data
        assert "results" in data
        assert "metadata" in data

        # 验证决策结构
        assert "final" in data["decision"]
        assert data["decision"]["final"] in ["pass", "warn", "rewrite", "reject"]

        # 验证结果结构
        assert "intimacy" in data["results"]
        intimacy_result = data["results"]["intimacy"]
        assert "score" in intimacy_result
        assert "label" in intimacy_result
        assert "reason" in intimacy_result
        assert "extra" in intimacy_result

        # 验证元数据
        assert data["metadata"]["dimensions"] == ["intimacy"]
        assert data["metadata"]["policy"] == "default"
        assert "duration_ms" in data["metadata"]

    def test_moderation_with_default_dimensions(self, client):
        """测试使用默认维度"""
        request_data = {
            "text": "你好",
            "context": {
                "profile": {"age": 25},
                "profile_version": "v1.0",
            },
        }

        response = client.post("/moderation/check", json=request_data)

        assert response.status_code == 200
        data = response.json()

        # 应该使用默认维度 ["intimacy"]
        assert data["metadata"]["dimensions"] == ["intimacy"]

    def test_moderation_with_intimate_text(self, client):
        """测试亲密文本"""
        request_data = {
            "text": "亲爱的，我好想你",
            "dimensions": ["intimacy"],
        }

        response = client.post("/moderation/check", json=request_data)

        assert response.status_code == 200
        data = response.json()

        # Mock 适配器应该识别"亲爱的"关键词并返回高分
        intimacy_result = data["results"]["intimacy"]
        assert intimacy_result["score"] >= 0.7

    def test_moderation_missing_text(self, client):
        """测试缺少必填字段"""
        request_data = {
            "dimensions": ["intimacy"],
        }

        response = client.post("/moderation/check", json=request_data)

        # 应该返回 422 验证错误
        assert response.status_code == 422

    def test_moderation_empty_text(self, client):
        """测试空文本"""
        request_data = {
            "text": "",
            "dimensions": ["intimacy"],
        }

        response = client.post("/moderation/check", json=request_data)

        # 应该返回 422 验证错误（text 有 min_length=1）
        assert response.status_code == 422

    def test_moderation_with_unknown_dimension(self, client):
        """测试未知维度"""
        request_data = {
            "text": "你好",
            "dimensions": ["unknown_dimension"],
        }

        response = client.post("/moderation/check", json=request_data)

        # 应该返回 400 错误
        assert response.status_code == 400


class TestAPIDocumentation:
    """API 文档测试"""

    def test_openapi_json(self, client):
        """测试 OpenAPI JSON 端点"""
        response = client.get("/openapi.json")

        assert response.status_code == 200
        data = response.json()

        assert "openapi" in data
        assert "info" in data
        assert "paths" in data

        # 验证端点存在
        assert "/moderation/check" in data["paths"]
        assert "/moderation/health" in data["paths"]

    def test_docs_endpoint(self, client):
        """测试 Swagger UI 端点"""
        response = client.get("/docs")

        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]

    def test_redoc_endpoint(self, client):
        """测试 ReDoc 端点"""
        response = client.get("/redoc")

        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]


class TestResponseFormat:
    """响应格式测试"""

    def test_response_format_compliance(self, client):
        """测试响应格式符合规范"""
        request_data = {
            "text": "测试文本",
            "dimensions": ["intimacy"],
        }

        response = client.post("/moderation/check", json=request_data)

        assert response.status_code == 200
        data = response.json()

        # 验证顶层结构
        assert set(data.keys()) == {"decision", "results", "metadata"}

        # 验证 decision 结构
        decision = data["decision"]
        assert "final" in decision
        assert "by" in decision
        assert "details" in decision

        # 验证 results 结构
        results = data["results"]
        assert isinstance(results, dict)
        for plugin_name, result in results.items():
            assert "score" in result
            assert "label" in result
            assert "reason" in result
            assert "extra" in result
            assert 0 <= result["score"] <= 1
            assert result["label"] in ["pass", "warn", "rewrite", "reject"]

        # 验证 metadata 结构
        metadata = data["metadata"]
        assert "dimensions" in metadata
        assert "policy" in metadata
        assert "duration_ms" in metadata
        assert isinstance(metadata["dimensions"], list)
        assert isinstance(metadata["duration_ms"], (int, float))
        assert metadata["duration_ms"] >= 0


class TestDimensionsParameter:
    """测试不同 dimensions 参数 - 验证需求 9.4"""

    def test_single_dimension(self, client):
        """测试单个维度"""
        request_data = {
            "text": "你好，很高兴认识你",
            "dimensions": ["intimacy"],
        }

        response = client.post("/moderation/check", json=request_data)

        assert response.status_code == 200
        data = response.json()

        # 验证只返回请求的维度结果
        assert "intimacy" in data["results"]
        assert len(data["results"]) == 1
        assert data["metadata"]["dimensions"] == ["intimacy"]

    def test_empty_dimensions_list(self, client):
        """测试空维度列表"""
        request_data = {
            "text": "你好",
            "dimensions": [],
        }

        response = client.post("/moderation/check", json=request_data)

        # 空维度列表应该返回空结果（没有插件执行）
        assert response.status_code == 200
        data = response.json()
        assert len(data["results"]) == 0
        assert data["metadata"]["dimensions"] == []
        assert data["decision"]["final"] == "pass"  # 没有插件时默认 pass

    def test_dimensions_order_preserved(self, client):
        """测试维度顺序保持一致"""
        request_data = {
            "text": "测试文本",
            "dimensions": ["intimacy"],
        }

        response = client.post("/moderation/check", json=request_data)

        assert response.status_code == 200
        data = response.json()

        # 验证返回的维度顺序与请求一致
        assert data["metadata"]["dimensions"] == ["intimacy"]

    def test_invalid_dimension(self, client):
        """测试无效的维度名称"""
        request_data = {
            "text": "你好",
            "dimensions": ["invalid_dimension"],
        }

        response = client.post("/moderation/check", json=request_data)

        # 应该返回 400 错误
        assert response.status_code == 400
        data = response.json()
        assert "detail" in data

    def test_mixed_valid_invalid_dimensions(self, client):
        """测试混合有效和无效的维度"""
        request_data = {
            "text": "你好",
            "dimensions": ["intimacy", "invalid_dimension"],
        }

        response = client.post("/moderation/check", json=request_data)

        # 应该返回 400 错误（包含无效维度）
        assert response.status_code == 400

    def test_duplicate_dimensions(self, client):
        """测试重复的维度"""
        request_data = {
            "text": "你好",
            "dimensions": ["intimacy", "intimacy"],
        }

        response = client.post("/moderation/check", json=request_data)

        # 应该正常处理，但只返回一次结果
        assert response.status_code == 200
        data = response.json()
        assert "intimacy" in data["results"]

    def test_dimensions_with_different_text_types(self, client):
        """测试不同文本类型的维度处理"""
        test_cases = [
            "普通文本",
            "亲爱的，我想你",  # 高亲密度
            "你好",  # 低亲密度
            "这是一段很长的文本，包含多种情感表达和内容",
        ]

        for text in test_cases:
            request_data = {
                "text": text,
                "dimensions": ["intimacy"],
            }

            response = client.post("/moderation/check", json=request_data)

            assert response.status_code == 200
            data = response.json()
            assert "intimacy" in data["results"]
            assert data["metadata"]["dimensions"] == ["intimacy"]


class TestPolicyParameter:
    """测试不同 policy 参数 - 验证需求 9.5"""

    def test_default_policy(self, client):
        """测试默认策略"""
        request_data = {
            "text": "你好",
            "dimensions": ["intimacy"],
            "policy": "default",
        }

        response = client.post("/moderation/check", json=request_data)

        assert response.status_code == 200
        data = response.json()

        # 验证使用了指定的策略
        assert data["metadata"]["policy"] == "default"

        # 验证决策结构正确
        assert "final" in data["decision"]
        assert data["decision"]["final"] in ["pass", "warn", "rewrite", "reject"]

    def test_policy_omitted_uses_default(self, client):
        """测试省略 policy 参数时使用默认策略"""
        request_data = {
            "text": "你好",
            "dimensions": ["intimacy"],
        }

        response = client.post("/moderation/check", json=request_data)

        assert response.status_code == 200
        data = response.json()

        # 应该使用默认策略
        assert data["metadata"]["policy"] == "default"

    def test_policy_decision_priority(self, client):
        """测试策略决策优先级"""
        # 测试高亲密度文本（应该触发 warn 或更高级别）
        request_data = {
            "text": "亲爱的宝贝，我好想你",
            "dimensions": ["intimacy"],
            "policy": "default",
        }

        response = client.post("/moderation/check", json=request_data)

        assert response.status_code == 200
        data = response.json()

        # 验证决策逻辑正确执行
        assert "final" in data["decision"]
        assert "by" in data["decision"]

        # 如果有插件返回非 pass，决策应该反映这一点
        intimacy_result = data["results"]["intimacy"]
        if intimacy_result["label"] != "pass":
            assert data["decision"]["final"] == intimacy_result["label"]
            assert data["decision"]["by"] == "intimacy"

    def test_policy_with_multiple_dimensions(self, client):
        """测试策略在多维度场景下的行为"""
        request_data = {
            "text": "测试文本",
            "dimensions": ["intimacy"],
            "policy": "default",
        }

        response = client.post("/moderation/check", json=request_data)

        assert response.status_code == 200
        data = response.json()

        # 验证策略正确处理所有维度的结果
        assert data["metadata"]["policy"] == "default"
        assert len(data["results"]) == len(request_data["dimensions"])

    def test_policy_consistency(self, client):
        """测试相同输入下策略决策的一致性"""
        request_data = {
            "text": "你好，很高兴认识你",
            "dimensions": ["intimacy"],
            "policy": "default",
        }

        # 发送多次相同请求
        responses = []
        for _ in range(3):
            response = client.post("/moderation/check", json=request_data)
            assert response.status_code == 200
            responses.append(response.json())

        # 验证决策一致性
        first_decision = responses[0]["decision"]["final"]
        for resp in responses[1:]:
            assert resp["decision"]["final"] == first_decision


class TestDimensionsAndPolicyInteraction:
    """测试 dimensions 和 policy 参数的交互 - 验证需求 9.4, 9.5"""

    def test_dimensions_and_policy_together(self, client):
        """测试同时指定 dimensions 和 policy"""
        request_data = {
            "text": "你好，很高兴认识你",
            "dimensions": ["intimacy"],
            "policy": "default",
        }

        response = client.post("/moderation/check", json=request_data)

        assert response.status_code == 200
        data = response.json()

        # 验证两个参数都被正确应用
        assert data["metadata"]["dimensions"] == ["intimacy"]
        assert data["metadata"]["policy"] == "default"

        # 验证结果包含所有请求的维度
        assert "intimacy" in data["results"]

    def test_different_dimensions_same_policy(self, client):
        """测试不同维度使用相同策略"""
        test_cases = [
            ["intimacy"],
        ]

        for dimensions in test_cases:
            request_data = {
                "text": "测试文本",
                "dimensions": dimensions,
                "policy": "default",
            }

            response = client.post("/moderation/check", json=request_data)

            assert response.status_code == 200
            data = response.json()

            # 验证策略一致
            assert data["metadata"]["policy"] == "default"

            # 验证返回了所有请求的维度
            for dim in dimensions:
                assert dim in data["results"]

    def test_full_request_with_all_parameters(self, client):
        """测试包含所有参数的完整请求"""
        request_data = {
            "text": "你好，很高兴认识你",
            "dimensions": ["intimacy"],
            "context": {
                "profile": {
                    "age": 25,
                    "gender": "female",
                    "persona": "温柔体贴",
                    "intimacy_stage": 1,
                },
                "profile_version": "v1.0",
            },
            "policy": "default",
        }

        response = client.post("/moderation/check", json=request_data)

        assert response.status_code == 200
        data = response.json()

        # 验证所有参数都被正确处理
        assert data["metadata"]["dimensions"] == ["intimacy"]
        assert data["metadata"]["policy"] == "default"
        assert "intimacy" in data["results"]
        assert "decision" in data

        # 验证决策结构完整
        assert "final" in data["decision"]
        assert "by" in data["decision"]
        assert "details" in data["decision"]

    def test_minimal_request_with_defaults(self, client):
        """测试最小请求（使用默认参数）"""
        request_data = {
            "text": "你好",
        }

        response = client.post("/moderation/check", json=request_data)

        assert response.status_code == 200
        data = response.json()

        # 验证使用了默认值
        assert "dimensions" in data["metadata"]
        assert "policy" in data["metadata"]
        assert len(data["results"]) > 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
