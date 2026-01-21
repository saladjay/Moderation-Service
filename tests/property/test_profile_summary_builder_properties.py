"""ProfileSummaryBuilder 属性测试

Feature: moderation-service, Property 7: Profile Summary 字段完整性
验证需求：4.2
"""

import re

import pytest
from hypothesis import given, strategies as st

from moderation_service.core.profile import ProfileSummaryBuilder


class TestProfileSummaryBuilderProperties:
    """ProfileSummaryBuilder 属性测试类"""
    
    @pytest.mark.property
    @given(
        age=st.one_of(st.none(), st.integers(min_value=0, max_value=120)),
        gender=st.one_of(st.none(), st.text(min_size=1, max_size=10)),
        persona=st.one_of(
            st.none(),
            st.text(min_size=1, max_size=100),
            st.lists(st.text(min_size=1, max_size=20), min_size=1, max_size=5)
        ),
        intimacy_stage=st.one_of(st.none(), st.integers(min_value=0, max_value=10)),
    )
    def test_property_7_v1_profile_summary_field_completeness(
        self,
        age,
        gender,
        persona,
        intimacy_stage,
    ):
        """
        属性 7：Profile Summary 字段完整性 (v1.0)
        
        对于任何用户画像，生成的 Profile_Summary 必须包含该画像版本模板中
        定义的所有关键字段（年龄、性别、人设、亲密阶段等）。
        
        验证需求：4.2
        """
        builder = ProfileSummaryBuilder()
        
        # 构造 v1.0 画像
        raw_profile = {
            "age": age,
            "gender": gender,
            "persona": persona,
            "intimacy_stage": intimacy_stage,
        }
        
        # 生成摘要
        summary = builder.build(raw_profile, "v1.0")
        
        # 验证所有 v1.0 模板字段都出现在摘要中
        v1_fields = ["age", "gender", "persona", "intimacy_stage"]
        
        for field in v1_fields:
            # 检查字段标签是否存在（中文标签）
            field_labels = {
                "age": "年龄:",
                "gender": "性别:",
                "persona": "人设:",
                "intimacy_stage": "亲密阶段:",
            }
            
            assert field_labels[field] in summary, (
                f"字段 '{field}' 的标签 '{field_labels[field]}' "
                f"未出现在摘要中: {summary}"
            )
    
    @pytest.mark.property
    @given(
        age=st.one_of(st.none(), st.integers(min_value=0, max_value=120)),
        gender=st.one_of(st.none(), st.text(min_size=1, max_size=10)),
        persona=st.one_of(
            st.none(),
            st.text(min_size=1, max_size=100),
            st.lists(st.text(min_size=1, max_size=20), min_size=1, max_size=5)
        ),
        intimacy_stage=st.one_of(st.none(), st.integers(min_value=0, max_value=10)),
        chat_style=st.one_of(st.none(), st.text(min_size=1, max_size=50)),
        attachment=st.one_of(st.none(), st.text(min_size=1, max_size=50)),
    )
    def test_property_7_v2_profile_summary_field_completeness(
        self,
        age,
        gender,
        persona,
        intimacy_stage,
        chat_style,
        attachment,
    ):
        """
        属性 7：Profile Summary 字段完整性 (v2.0)
        
        对于任何用户画像，生成的 Profile_Summary 必须包含该画像版本模板中
        定义的所有关键字段（年龄、性别、人设、亲密阶段、沟通风格、依恋类型等）。
        
        验证需求：4.2
        """
        builder = ProfileSummaryBuilder()
        
        # 构造 v2.0 画像
        raw_profile = {
            "age": age,
            "gender": gender,
            "persona": persona,
            "intimacy_stage": intimacy_stage,
            "chat_style": chat_style,
            "attachment": attachment,
        }
        
        # 生成摘要
        summary = builder.build(raw_profile, "v2.0")
        
        # 验证所有 v2.0 模板字段都出现在摘要中
        v2_fields = [
            "age",
            "gender",
            "persona",
            "intimacy_stage",
            "chat_style",
            "attachment",
        ]
        
        for field in v2_fields:
            # 检查字段标签是否存在（中文标签）
            field_labels = {
                "age": "年龄:",
                "gender": "性别:",
                "persona": "人设:",
                "intimacy_stage": "亲密阶段:",
                "chat_style": "沟通风格:",
                "attachment": "依恋类型:",
            }
            
            assert field_labels[field] in summary, (
                f"字段 '{field}' 的标签 '{field_labels[field]}' "
                f"未出现在摘要中: {summary}"
            )
    
    @pytest.mark.property
    @given(
        profile_data=st.dictionaries(
            keys=st.text(min_size=1, max_size=20),
            values=st.one_of(
                st.none(),
                st.integers(),
                st.text(min_size=0, max_size=100),
                st.lists(st.text(min_size=1, max_size=20), min_size=0, max_size=5),
            ),
            min_size=0,
            max_size=10,
        )
    )
    def test_property_7_field_completeness_with_arbitrary_profiles(
        self,
        profile_data,
    ):
        """
        属性 7：Profile Summary 字段完整性（任意画像数据）
        
        对于任何用户画像数据（包括缺失字段的情况），生成的 Profile_Summary
        必须包含该画像版本模板中定义的所有关键字段标签。
        
        验证需求：4.2
        """
        builder = ProfileSummaryBuilder()
        
        # 测试 v1.0
        summary_v1 = builder.build(profile_data, "v1.0")
        
        # v1.0 必须包含的字段标签
        v1_labels = ["年龄:", "性别:", "人设:", "亲密阶段:"]
        
        for label in v1_labels:
            assert label in summary_v1, (
                f"v1.0 摘要缺少字段标签 '{label}': {summary_v1}"
            )
        
        # 测试 v2.0
        summary_v2 = builder.build(profile_data, "v2.0")
        
        # v2.0 必须包含的字段标签
        v2_labels = [
            "年龄:",
            "性别:",
            "人设:",
            "亲密阶段:",
            "沟通风格:",
            "依恋类型:",
        ]
        
        for label in v2_labels:
            assert label in summary_v2, (
                f"v2.0 摘要缺少字段标签 '{label}': {summary_v2}"
            )
    
    @pytest.mark.property
    @given(
        profile_data=st.dictionaries(
            keys=st.text(min_size=1, max_size=20),
            values=st.one_of(
                st.none(),
                st.integers(),
                st.text(min_size=0, max_size=100),
            ),
            min_size=0,
            max_size=10,
        )
    )
    def test_property_7_field_order_consistency(
        self,
        profile_data,
    ):
        """
        属性 7 扩展：字段顺序一致性
        
        对于任何用户画像，生成的 Profile_Summary 中字段的顺序必须与模板定义的顺序一致。
        这确保了向后兼容性（需求 5.5）。
        
        验证需求：4.2, 5.5
        """
        builder = ProfileSummaryBuilder()
        
        # 测试 v1.0
        summary_v1 = builder.build(profile_data, "v1.0")
        
        # 提取字段标签的位置
        v1_labels = ["年龄:", "性别:", "人设:", "亲密阶段:"]
        positions_v1 = [summary_v1.find(label) for label in v1_labels]
        
        # 验证字段按顺序出现（位置递增）
        for i in range(len(positions_v1) - 1):
            assert positions_v1[i] < positions_v1[i + 1], (
                f"v1.0 字段顺序不正确: {v1_labels[i]} 应该在 {v1_labels[i + 1]} 之前"
            )
        
        # 测试 v2.0
        summary_v2 = builder.build(profile_data, "v2.0")
        
        # 提取字段标签的位置
        v2_labels = [
            "年龄:",
            "性别:",
            "人设:",
            "亲密阶段:",
            "沟通风格:",
            "依恋类型:",
        ]
        positions_v2 = [summary_v2.find(label) for label in v2_labels]
        
        # 验证字段按顺序出现（位置递增）
        for i in range(len(positions_v2) - 1):
            assert positions_v2[i] < positions_v2[i + 1], (
                f"v2.0 字段顺序不正确: {v2_labels[i]} 应该在 {v2_labels[i + 1]} 之前"
            )
