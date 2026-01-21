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


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
