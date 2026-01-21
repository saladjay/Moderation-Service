"""ProfileSummaryBuilder 版本兼容性属性测试

Feature: moderation-service, Property 8: 画像版本向后兼容性
验证需求：5.7
"""

import pytest
from hypothesis import given, strategies as st, assume

from moderation_service.core.profile import ProfileSummaryBuilder


class TestProfileVersionCompatibility:
    """ProfileSummaryBuilder 版本兼容性属性测试类"""
    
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
    def test_property_8_v1_profile_in_v2_template(
        self,
        age,
        gender,
        persona,
        intimacy_stage,
    ):
        """
        属性 8：画像版本向后兼容性 - v1.0 画像在 v2.0 模板中
        
        对于任何老版本（v1.0）的用户画像样本，系统必须能够正确解析和处理，
        即使该样本缺少新版本（v2.0）中定义的字段。
        
        验证需求：5.7
        """
        builder = ProfileSummaryBuilder()
        
        # 构造 v1.0 画像（只包含 v1.0 字段）
        v1_profile = {
            "age": age,
            "gender": gender,
            "persona": persona,
            "intimacy_stage": intimacy_stage,
        }
        
        # 使用 v2.0 模板处理 v1.0 画像
        summary = builder.build(v1_profile, "v2.0")
        
        # 验证：老字段应该正常显示
        assert "年龄:" in summary
        assert "性别:" in summary
        assert "人设:" in summary
        assert "亲密阶段:" in summary
        
        # 验证：新字段应该显示为"未知"（因为 v1.0 画像中不存在）
        assert "沟通风格:未知" in summary
        assert "依恋类型:未知" in summary
        
        # 验证：摘要不应该为空或抛出异常
        assert len(summary) > 0
        assert summary.strip() != ""
    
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
    def test_property_8_v1_profile_field_order_preserved_in_v2(
        self,
        age,
        gender,
        persona,
        intimacy_stage,
    ):
        """
        属性 8 扩展：老字段顺序保持不变
        
        当用户画像版本升级时，系统必须保持老字段在 Profile_Summary 中的顺序不变。
        这确保了向后兼容性和语义连续性。
        
        验证需求：5.5, 5.7
        """
        builder = ProfileSummaryBuilder()
        
        # 构造 v1.0 画像
        v1_profile = {
            "age": age,
            "gender": gender,
            "persona": persona,
            "intimacy_stage": intimacy_stage,
        }
        
        # 使用 v2.0 模板处理
        summary_v2 = builder.build(v1_profile, "v2.0")
        
        # v1.0 字段在 v2.0 模板中的顺序应该保持不变
        v1_labels = ["年龄:", "性别:", "人设:", "亲密阶段:"]
        positions = [summary_v2.find(label) for label in v1_labels]
        
        # 验证所有 v1.0 字段都存在
        for i, pos in enumerate(positions):
            assert pos >= 0, f"v1.0 字段 '{v1_labels[i]}' 在 v2.0 摘要中缺失"
        
        # 验证 v1.0 字段的相对顺序保持不变
        for i in range(len(positions) - 1):
            assert positions[i] < positions[i + 1], (
                f"v1.0 字段顺序在 v2.0 模板中改变: "
                f"{v1_labels[i]} 应该在 {v1_labels[i + 1]} 之前"
            )
    
    @pytest.mark.property
    @given(
        # 生成包含部分 v1.0 字段的画像
        profile_subset=st.dictionaries(
            keys=st.sampled_from(["age", "gender", "persona", "intimacy_stage"]),
            values=st.one_of(
                st.none(),
                st.integers(min_value=0, max_value=120),
                st.text(min_size=1, max_size=100),
            ),
            min_size=0,
            max_size=4,
        )
    )
    def test_property_8_partial_v1_profile_in_v2_template(
        self,
        profile_subset,
    ):
        """
        属性 8 扩展：部分 v1.0 字段的兼容性
        
        对于任何包含部分 v1.0 字段的用户画像，系统必须能够正确处理，
        缺失的字段应该显示为"未知"。
        
        验证需求：5.7
        """
        builder = ProfileSummaryBuilder()
        
        # 使用 v2.0 模板处理部分 v1.0 画像
        summary = builder.build(profile_subset, "v2.0")
        
        # 验证：所有 v2.0 模板字段都应该出现
        v2_labels = [
            "年龄:",
            "性别:",
            "人设:",
            "亲密阶段:",
            "沟通风格:",
            "依恋类型:",
        ]
        
        for label in v2_labels:
            assert label in summary, f"v2.0 字段标签 '{label}' 缺失"
        
        # 验证：摘要不应该为空
        assert len(summary) > 0
    
    @pytest.mark.property
    @given(
        age=st.one_of(st.none(), st.integers(min_value=0, max_value=120)),
        gender=st.one_of(st.none(), st.text(min_size=1, max_size=10)),
        persona=st.one_of(
            st.none(),
            st.text(min_size=1, max_size=100),
        ),
        intimacy_stage=st.one_of(st.none(), st.integers(min_value=0, max_value=10)),
        chat_style=st.one_of(st.none(), st.text(min_size=1, max_size=50)),
        attachment=st.one_of(st.none(), st.text(min_size=1, max_size=50)),
    )
    def test_property_8_v2_profile_in_v1_template_ignores_new_fields(
        self,
        age,
        gender,
        persona,
        intimacy_stage,
        chat_style,
        attachment,
    ):
        """
        属性 8 扩展：新版本画像在老模板中的处理
        
        对于任何包含新字段的 v2.0 画像，使用 v1.0 模板时应该忽略新字段，
        只显示 v1.0 模板中定义的字段。
        
        验证需求：5.7
        """
        builder = ProfileSummaryBuilder()
        
        # 构造 v2.0 画像（包含所有字段）
        v2_profile = {
            "age": age,
            "gender": gender,
            "persona": persona,
            "intimacy_stage": intimacy_stage,
            "chat_style": chat_style,
            "attachment": attachment,
        }
        
        # 使用 v1.0 模板处理 v2.0 画像
        summary = builder.build(v2_profile, "v1.0")
        
        # 验证：只包含 v1.0 字段
        assert "年龄:" in summary
        assert "性别:" in summary
        assert "人设:" in summary
        assert "亲密阶段:" in summary
        
        # 验证：不包含 v2.0 新增字段
        assert "沟通风格:" not in summary
        assert "依恋类型:" not in summary
    
    @pytest.mark.property
    @given(
        # 生成包含额外未知字段的画像
        v1_fields=st.fixed_dictionaries({
            "age": st.one_of(st.none(), st.integers(min_value=0, max_value=120)),
            "gender": st.one_of(st.none(), st.text(min_size=1, max_size=10)),
            "persona": st.one_of(st.none(), st.text(min_size=1, max_size=100)),
            "intimacy_stage": st.one_of(st.none(), st.integers(min_value=0, max_value=10)),
        }),
        extra_fields=st.dictionaries(
            keys=st.text(min_size=1, max_size=20).filter(
                lambda x: x not in ["age", "gender", "persona", "intimacy_stage", 
                                   "chat_style", "attachment"]
            ),
            values=st.one_of(
                st.none(),
                st.integers(),
                st.text(min_size=1, max_size=50),
            ),
            min_size=0,
            max_size=5,
        )
    )
    def test_property_8_profile_with_unknown_fields(
        self,
        v1_fields,
        extra_fields,
    ):
        """
        属性 8 扩展：包含未知字段的画像兼容性
        
        对于任何包含未知字段（不在模板中定义）的用户画像，
        系统必须能够正确处理，忽略未知字段而不抛出异常。
        
        验证需求：5.7
        """
        builder = ProfileSummaryBuilder()
        
        # 合并 v1.0 字段和额外字段
        profile_with_extras = {**v1_fields, **extra_fields}
        
        # 使用 v1.0 模板处理
        summary_v1 = builder.build(profile_with_extras, "v1.0")
        
        # 验证：v1.0 字段都应该出现
        assert "年龄:" in summary_v1
        assert "性别:" in summary_v1
        assert "人设:" in summary_v1
        assert "亲密阶段:" in summary_v1
        
        # 验证：摘要不应该为空
        assert len(summary_v1) > 0
        
        # 使用 v2.0 模板处理
        summary_v2 = builder.build(profile_with_extras, "v2.0")
        
        # 验证：v2.0 字段都应该出现
        assert "年龄:" in summary_v2
        assert "性别:" in summary_v2
        assert "人设:" in summary_v2
        assert "亲密阶段:" in summary_v2
        assert "沟通风格:" in summary_v2
        assert "依恋类型:" in summary_v2
        
        # 验证：摘要不应该为空
        assert len(summary_v2) > 0
    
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
            max_size=15,
        )
    )
    def test_property_8_arbitrary_profile_never_crashes(
        self,
        profile_data,
    ):
        """
        属性 8 扩展：任意画像数据不会导致崩溃
        
        对于任何用户画像数据（包括空画像、缺失字段、额外字段等），
        系统必须能够正确处理而不抛出异常。
        
        验证需求：5.7
        """
        builder = ProfileSummaryBuilder()
        
        # 测试 v1.0 模板
        try:
            summary_v1 = builder.build(profile_data, "v1.0")
            # 验证返回了有效的摘要
            assert isinstance(summary_v1, str)
            assert len(summary_v1) > 0
        except ValueError as e:
            # 只有未知版本号才应该抛出 ValueError
            pytest.fail(f"v1.0 模板处理任意画像时不应该抛出异常: {e}")
        
        # 测试 v2.0 模板
        try:
            summary_v2 = builder.build(profile_data, "v2.0")
            # 验证返回了有效的摘要
            assert isinstance(summary_v2, str)
            assert len(summary_v2) > 0
        except ValueError as e:
            # 只有未知版本号才应该抛出 ValueError
            pytest.fail(f"v2.0 模板处理任意画像时不应该抛出异常: {e}")
