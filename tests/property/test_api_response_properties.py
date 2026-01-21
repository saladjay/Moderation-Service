"""API 响应格式属性测试

Feature: moderation-service
- Property 15: API 响应格式一致性

验证需求：9.3, 9.6, 9.7
"""

import pytest
from hypothesis import given, strategies as st, settings
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, MagicMock, patch

from moderation_service.api.app import create_app
from moderation_service.core.service import ModerationService
from moderation_service.api.models import ModerationResponse
from moderation_service.api.adapters import MockThirdPartyAdapter


class TestAPIResponseProperties:
    """API 响应格式属性测试类"""
    
    def _create_test_client(self):
        """创建测试客户端（用于属性测试）"""
        # 使用 Mock 适配器进行测试
        mock_adapter = MockThirdPartyAdapter(default_score=0.3)
        
        plugin_config = {
            "intimacy": {
                "threshold": 0.6,
                "third_party_adapter": mock_adapter,
            }
        }
        
        app = create_app(
            plugin_config=plugin_config,
            default_policy="default",
            default_dimensions=["intimacy"],
        )
        
        return TestClient(app)
    
    @pytest.mark.property
    @given(
        text=st.text(min_size=1, max_size=1000),
        dimensions=st.one_of(
            st.none(),
            st.lists(
                st.sampled_from(["intimacy"]),
                min_size=1,
                max_size=1,
                unique=True
            )
        ),
        age=st.one_of(st.none(), st.integers(min_value=0, max_value=120)),
        gender=st.one_of(st.none(), st.text(min_size=1, max_size=10)),
        persona=st.one_of(st.none(), st.text(min_size=1, max_size=100)),
        intimacy_stage=st.one_of(st.none(), st.integers(min_value=0, max_value=10)),
        policy=st.one_of(st.none(), st.sampled_from(["default", "strict", "lenient"])),
    )
    @settings(max_examples=100)
    def test_property_15_api_response_format_consistency(
        self,
        text,
        dimensions,
        age,
        gender,
        persona,
        intimacy_stage,
        policy,
    ):
        """
        属性 15：API 响应格式一致性
        
        对于任何有效的审核请求，API 响应必须包含 decision 和 results 两个顶层字段，
        其中 results 包含所有启用的审核维度的详细结果。
        
        验证需求：9.3, 9.6, 9.7
        """
        # 创建测试客户端
        with self._create_test_client() as client:
            # 构造请求体
            request_body = {
                "text": text,
            }
            
            if dimensions is not None:
                request_body["dimensions"] = dimensions
            
            if any([age, gender, persona, intimacy_stage]):
                request_body["context"] = {
                    "profile": {
                        "age": age,
                        "gender": gender,
                        "persona": persona,
                        "intimacy_stage": intimacy_stage,
                    },
                    "profile_version": "v1.0"
                }
            
            if policy is not None:
                request_body["policy"] = policy
            
            # 发送请求
            response = client.post("/moderation/check", json=request_body)
            
            # 验证响应状态码
            assert response.status_code == 200, (
                f"API 应该返回 200 状态码，但得到 {response.status_code}, "
                f"响应内容: {response.text}"
            )
            
            # 解析响应
            response_data = response.json()
            
            # 验证顶层字段存在（需求 9.3）
            assert "decision" in response_data, (
                f"响应必须包含 'decision' 字段，但响应为: {response_data.keys()}"
            )
            assert "results" in response_data, (
                f"响应必须包含 'results' 字段，但响应为: {response_data.keys()}"
            )
            assert "metadata" in response_data, (
                f"响应必须包含 'metadata' 字段，但响应为: {response_data.keys()}"
            )
            
            # 验证 decision 字段结构（需求 9.7）
            decision = response_data["decision"]
            assert isinstance(decision, dict), (
                f"decision 必须是字典类型，但得到 {type(decision)}"
            )
            assert "final" in decision, (
                f"decision 必须包含 'final' 字段，但得到: {decision.keys()}"
            )
            assert decision["final"] in ["pass", "warn", "rewrite", "reject"], (
                f"decision.final 必须是有效的决策标签，但得到: {decision['final']}"
            )
            assert "by" in decision, (
                f"decision 必须包含 'by' 字段（触发决策的维度），但得到: {decision.keys()}"
            )
            
            # 验证 results 字段结构（需求 9.6）
            results = response_data["results"]
            assert isinstance(results, dict), (
                f"results 必须是字典类型，但得到 {type(results)}"
            )
            
            # 验证 results 包含所有启用的审核维度
            expected_dimensions = dimensions if dimensions else ["intimacy"]
            for dimension in expected_dimensions:
                assert dimension in results, (
                    f"results 必须包含维度 '{dimension}'，但只有: {results.keys()}"
                )
                
                # 验证每个维度的结果格式
                dimension_result = results[dimension]
                assert isinstance(dimension_result, dict), (
                    f"维度 '{dimension}' 的结果必须是字典类型，但得到 {type(dimension_result)}"
                )
                
                # 验证必需字段
                assert "score" in dimension_result, (
                    f"维度 '{dimension}' 的结果必须包含 'score' 字段"
                )
                assert "label" in dimension_result, (
                    f"维度 '{dimension}' 的结果必须包含 'label' 字段"
                )
                assert "reason" in dimension_result, (
                    f"维度 '{dimension}' 的结果必须包含 'reason' 字段"
                )
                assert "extra" in dimension_result, (
                    f"维度 '{dimension}' 的结果必须包含 'extra' 字段"
                )
                
                # 验证字段类型和值
                assert isinstance(dimension_result["score"], (int, float)), (
                    f"维度 '{dimension}' 的 score 必须是数字类型"
                )
                assert 0.0 <= dimension_result["score"] <= 1.0, (
                    f"维度 '{dimension}' 的 score 必须在 [0, 1] 范围内，但得到 {dimension_result['score']}"
                )
                assert dimension_result["label"] in ["pass", "warn", "rewrite", "reject"], (
                    f"维度 '{dimension}' 的 label 必须是有效值，但得到 {dimension_result['label']}"
                )
                assert isinstance(dimension_result["reason"], str), (
                    f"维度 '{dimension}' 的 reason 必须是字符串类型"
                )
                assert isinstance(dimension_result["extra"], dict), (
                    f"维度 '{dimension}' 的 extra 必须是字典类型"
                )
            
            # 验证 metadata 字段结构
            metadata = response_data["metadata"]
            assert isinstance(metadata, dict), (
                f"metadata 必须是字典类型，但得到 {type(metadata)}"
            )
            assert "dimensions" in metadata, (
                f"metadata 必须包含 'dimensions' 字段"
            )
            assert "policy" in metadata, (
                f"metadata 必须包含 'policy' 字段"
            )
            assert "duration_ms" in metadata, (
                f"metadata 必须包含 'duration_ms' 字段"
            )
    
    @pytest.mark.property
    @given(
        text=st.text(min_size=1, max_size=1000),
        dimensions=st.lists(
            st.sampled_from(["intimacy"]),
            min_size=1,
            max_size=1,
            unique=True
        ),
    )
    @settings(max_examples=100)
    def test_property_15_results_match_requested_dimensions(
        self,
        text,
        dimensions,
    ):
        """
        属性 15：results 包含所有请求的审核维度
        
        对于任何有效的审核请求，响应中的 results 字段必须包含所有请求的审核维度，
        不多不少。
        
        验证需求：9.6
        """
        # 创建测试客户端
        with self._create_test_client() as client:
            # 构造请求体
            request_body = {
                "text": text,
                "dimensions": dimensions,
            }
            
            # 发送请求
            response = client.post("/moderation/check", json=request_body)
            
            # 验证响应状态码
            assert response.status_code == 200
            
            # 解析响应
            response_data = response.json()
            results = response_data["results"]
            
            # 验证 results 包含所有请求的维度
            assert set(results.keys()) == set(dimensions), (
                f"results 应该包含维度 {dimensions}，但得到 {list(results.keys())}"
            )
            
            # 验证没有额外的维度
            for dimension in results.keys():
                assert dimension in dimensions, (
                    f"results 包含未请求的维度 '{dimension}'"
                )
    
    @pytest.mark.property
    @given(
        text=st.text(min_size=1, max_size=1000),
        final_decision=st.sampled_from(["pass", "warn", "rewrite", "reject"]),
    )
    @settings(max_examples=100)
    def test_property_15_decision_field_completeness(
        self,
        text,
        final_decision,
    ):
        """
        属性 15：decision 字段完整性
        
        对于任何有效的审核请求，响应中的 decision 字段必须包含 final 和 by 字段，
        其中 final 是最终决策，by 是触发决策的维度（可能为 null）。
        
        验证需求：9.7
        """
        # 创建测试客户端
        with self._create_test_client() as client:
            # 构造请求体
            request_body = {
                "text": text,
                "dimensions": ["intimacy"],
            }
            
            # 发送请求
            response = client.post("/moderation/check", json=request_body)
            
            # 验证响应状态码
            assert response.status_code == 200
            
            # 解析响应
            response_data = response.json()
            decision = response_data["decision"]
            
            # 验证 decision 字段完整性
            assert "final" in decision, (
                "decision 必须包含 'final' 字段"
            )
            assert "by" in decision, (
                "decision 必须包含 'by' 字段"
            )
            
            # 验证 final 字段值
            assert decision["final"] in ["pass", "warn", "rewrite", "reject"], (
                f"decision.final 必须是有效值，但得到 '{decision['final']}'"
            )
            
            # 验证 by 字段类型
            assert decision["by"] is None or isinstance(decision["by"], str), (
                f"by 应该是 None 或字符串类型，但得到 {type(decision['by'])}"
            )
    
    @pytest.mark.property
    @given(
        text=st.text(min_size=1, max_size=1000),
    )
    @settings(max_examples=100)
    def test_property_15_response_validates_against_schema(
        self,
        text,
    ):
        """
        属性 15：响应符合 Pydantic 模型定义
        
        对于任何有效的审核请求，API 响应必须能够被 ModerationResponse 模型验证通过。
        
        验证需求：9.3
        """
        # 创建测试客户端
        with self._create_test_client() as client:
            # 构造请求体
            request_body = {
                "text": text,
                "dimensions": ["intimacy"],
            }
            
            # 发送请求
            response = client.post("/moderation/check", json=request_body)
            
            # 验证响应状态码
            assert response.status_code == 200
            
            # 解析响应
            response_data = response.json()
            
            # 验证响应能够被 ModerationResponse 模型验证
            try:
                validated_response = ModerationResponse(**response_data)
            except Exception as e:
                pytest.fail(
                    f"响应无法通过 ModerationResponse 模型验证: {e}\n"
                    f"响应数据: {response_data}"
                )
            
            # 验证模型字段
            assert validated_response.decision is not None
            assert validated_response.results is not None
            assert validated_response.metadata is not None
            
            # 验证 decision 字段
            assert validated_response.decision.final in ["pass", "warn", "rewrite", "reject"]
            
            # 验证 results 字段
            assert len(validated_response.results) > 0
            for dimension, result in validated_response.results.items():
                assert 0.0 <= result.score <= 1.0
                assert result.label in ["pass", "warn", "rewrite", "reject"]
                assert isinstance(result.reason, str)
                assert isinstance(result.extra, dict)
            
            # 验证 metadata 字段
            assert len(validated_response.metadata.dimensions) > 0
            assert validated_response.metadata.policy is not None
            assert validated_response.metadata.duration_ms >= 0.0
    
    @pytest.mark.property
    @given(
        text=st.text(min_size=1, max_size=1000),
        num_dimensions=st.integers(min_value=1, max_value=1),  # 当前只有 intimacy
    )
    @settings(max_examples=100)
    def test_property_15_all_dimensions_have_complete_results(
        self,
        text,
        num_dimensions,
    ):
        """
        属性 15：所有维度都有完整的结果
        
        对于任何有效的审核请求，响应中的每个审核维度都必须有完整的结果，
        包含 score、label、reason 和 extra 字段。
        
        验证需求：9.6
        """
        # 创建测试客户端
        with self._create_test_client() as client:
            # 当前只支持 intimacy 维度
            dimensions = ["intimacy"]
            
            # 构造请求体
            request_body = {
                "text": text,
                "dimensions": dimensions,
            }
            
            # 发送请求
            response = client.post("/moderation/check", json=request_body)
            
            # 验证响应状态码
            assert response.status_code == 200
            
            # 解析响应
            response_data = response.json()
            results = response_data["results"]
            
            # 验证每个维度都有完整的结果
            for dimension in dimensions:
                assert dimension in results, (
                    f"维度 '{dimension}' 缺失"
                )
                
                result = results[dimension]
                
                # 验证必需字段存在
                required_fields = ["score", "label", "reason", "extra"]
                for field in required_fields:
                    assert field in result, (
                        f"维度 '{dimension}' 的结果缺少 '{field}' 字段"
                    )
                
                # 验证字段类型
                assert isinstance(result["score"], (int, float)), (
                    f"维度 '{dimension}' 的 score 类型错误"
                )
                assert isinstance(result["label"], str), (
                    f"维度 '{dimension}' 的 label 类型错误"
                )
                assert isinstance(result["reason"], str), (
                    f"维度 '{dimension}' 的 reason 类型错误"
                )
                assert isinstance(result["extra"], dict), (
                    f"维度 '{dimension}' 的 extra 类型错误"
                )
                
                # 验证字段值
                assert 0.0 <= result["score"] <= 1.0, (
                    f"维度 '{dimension}' 的 score 超出范围"
                )
                assert result["label"] in ["pass", "warn", "rewrite", "reject"], (
                    f"维度 '{dimension}' 的 label 值无效"
                )


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
