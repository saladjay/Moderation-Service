"""联合 Embedding 生成属性测试

Feature: moderation-service, Property 6: 联合 Embedding 生成
验证需求：4.3, 4.5
"""

import pytest
from hypothesis import given, strategies as st, assume

from moderation_service.core.profile import EmbeddingManager, ProfileSummaryBuilder


class TestJointEmbeddingProperties:
    """联合 Embedding 生成属性测试类"""
    
    @pytest.mark.property
    @given(
        text=st.text(min_size=1, max_size=500),
        age=st.one_of(st.none(), st.integers(min_value=0, max_value=120)),
        gender=st.one_of(st.none(), st.text(min_size=1, max_size=10)),
        persona=st.one_of(
            st.none(),
            st.text(min_size=1, max_size=100),
            st.lists(st.text(min_size=1, max_size=20), min_size=1, max_size=5)
        ),
        intimacy_stage=st.one_of(st.none(), st.integers(min_value=0, max_value=10)),
    )
    @pytest.mark.asyncio
    async def test_property_6_joint_embedding_includes_both_text_and_profile(
        self,
        text,
        age,
        gender,
        persona,
        intimacy_stage,
    ):
        """
        属性 6：联合 Embedding 生成
        
        对于任何文本和用户画像，生成的 embedding 必须基于文本和 Profile_Summary 
        的拼接输入，而不是单独的文本或画像。
        
        验证需求：4.3, 4.5
        """
        # 捕获传递给 embed_fn 的输入
        captured_input = None
        
        async def capture_embed_fn(input_text: str) -> list[float]:
            nonlocal captured_input
            captured_input = input_text
            # 返回固定长度的向量
            return [0.1] * 128
        
        # 初始化组件
        profile_builder = ProfileSummaryBuilder()
        embedding_manager = EmbeddingManager(
            embed_fn=capture_embed_fn,
            active_version="v2025_01",
            profile_builder=profile_builder
        )
        
        # 构造用户画像
        raw_profile = {
            "age": age,
            "gender": gender,
            "persona": persona,
            "intimacy_stage": intimacy_stage,
        }
        
        # 生成联合 embedding
        result = await embedding_manager.generate_joint_embedding(
            text=text,
            raw_profile=raw_profile,
            profile_version="v1.0"
        )
        
        # 验证 embed_fn 接收到的输入包含文本和画像摘要
        assert captured_input is not None, "embed_fn 未被调用"
        
        # 验证输入格式包含 "句子:" 和 "用户画像描述:" 标记
        assert "句子:" in captured_input, (
            f"联合输入缺少文本标记 '句子:': {captured_input}"
        )
        assert "用户画像描述:" in captured_input, (
            f"联合输入缺少画像标记 '用户画像描述:': {captured_input}"
        )
        
        # 验证输入包含原始文本
        assert text in captured_input, (
            f"联合输入不包含原始文本 '{text}': {captured_input}"
        )
        
        # 验证输入包含画像摘要的关键字段标签
        profile_summary = result["profile_summary"]
        v1_field_labels = ["年龄:", "性别:", "人设:", "亲密阶段:"]
        
        for label in v1_field_labels:
            assert label in captured_input, (
                f"联合输入不包含画像字段标签 '{label}': {captured_input}"
            )
        
        # 验证输入包含完整的画像摘要
        assert profile_summary in captured_input, (
            f"联合输入不包含完整的画像摘要: {captured_input}"
        )
    
    @pytest.mark.property
    @given(
        text=st.text(min_size=1, max_size=500),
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
    @pytest.mark.asyncio
    async def test_property_6_joint_embedding_v2_profile(
        self,
        text,
        age,
        gender,
        persona,
        intimacy_stage,
        chat_style,
        attachment,
    ):
        """
        属性 6：联合 Embedding 生成 (v2.0 画像)
        
        对于任何文本和 v2.0 用户画像，生成的 embedding 必须基于文本和 
        Profile_Summary 的拼接输入，包含 v2.0 特有的字段。
        
        验证需求：4.3, 4.5
        """
        captured_input = None
        
        async def capture_embed_fn(input_text: str) -> list[float]:
            nonlocal captured_input
            captured_input = input_text
            return [0.2] * 256
        
        profile_builder = ProfileSummaryBuilder()
        embedding_manager = EmbeddingManager(
            embed_fn=capture_embed_fn,
            active_version="v2025_02",
            profile_builder=profile_builder
        )
        
        raw_profile = {
            "age": age,
            "gender": gender,
            "persona": persona,
            "intimacy_stage": intimacy_stage,
            "chat_style": chat_style,
            "attachment": attachment,
        }
        
        result = await embedding_manager.generate_joint_embedding(
            text=text,
            raw_profile=raw_profile,
            profile_version="v2.0"
        )
        
        # 验证联合输入包含文本和画像
        assert captured_input is not None
        assert "句子:" in captured_input
        assert "用户画像描述:" in captured_input
        assert text in captured_input
        
        # 验证包含 v2.0 特有字段
        v2_field_labels = [
            "年龄:", "性别:", "人设:", "亲密阶段:",
            "沟通风格:", "依恋类型:"
        ]
        
        for label in v2_field_labels:
            assert label in captured_input, (
                f"v2.0 联合输入不包含字段标签 '{label}': {captured_input}"
            )
    
    @pytest.mark.property
    @given(
        text=st.text(min_size=1, max_size=500),
        profile_data=st.dictionaries(
            keys=st.text(min_size=1, max_size=20),
            values=st.one_of(
                st.none(),
                st.integers(),
                st.text(min_size=0, max_size=100),
            ),
            min_size=0,
            max_size=10,
        ),
    )
    @pytest.mark.asyncio
    async def test_property_6_embedding_not_text_only(
        self,
        text,
        profile_data,
    ):
        """
        属性 6：Embedding 不是仅基于文本
        
        对于任何文本和用户画像，传递给 embed_fn 的输入必须不等于原始文本，
        证明 embedding 不是仅基于文本生成的。
        
        验证需求：4.3, 4.5
        """
        captured_input = None
        
        async def capture_embed_fn(input_text: str) -> list[float]:
            nonlocal captured_input
            captured_input = input_text
            return [0.3] * 64
        
        profile_builder = ProfileSummaryBuilder()
        embedding_manager = EmbeddingManager(
            embed_fn=capture_embed_fn,
            active_version="v2025_01",
            profile_builder=profile_builder
        )
        
        await embedding_manager.generate_joint_embedding(
            text=text,
            raw_profile=profile_data,
            profile_version="v1.0"
        )
        
        # 验证输入不等于原始文本（证明包含了画像信息）
        assert captured_input != text, (
            f"联合输入等于原始文本，未包含画像信息: {captured_input}"
        )
        
        # 验证输入长度大于原始文本（包含了额外的画像信息）
        assert len(captured_input) > len(text), (
            f"联合输入长度 ({len(captured_input)}) 不大于原始文本长度 ({len(text)})"
        )
    
    @pytest.mark.property
    @given(
        text=st.text(min_size=1, max_size=500),
        profile_data=st.dictionaries(
            keys=st.text(min_size=1, max_size=20),
            values=st.one_of(
                st.none(),
                st.integers(),
                st.text(min_size=0, max_size=100),
            ),
            min_size=0,
            max_size=10,
        ),
    )
    @pytest.mark.asyncio
    async def test_property_6_result_structure_completeness(
        self,
        text,
        profile_data,
    ):
        """
        属性 6：结果结构完整性
        
        对于任何文本和用户画像，generate_joint_embedding 返回的结果必须包含
        embedding、embedding_version、profile_version 和 profile_summary 四个字段。
        
        验证需求：4.3, 4.5
        """
        async def mock_embed_fn(input_text: str) -> list[float]:
            return [0.5] * 128
        
        profile_builder = ProfileSummaryBuilder()
        embedding_manager = EmbeddingManager(
            embed_fn=mock_embed_fn,
            active_version="v2025_01",
            profile_builder=profile_builder
        )
        
        result = await embedding_manager.generate_joint_embedding(
            text=text,
            raw_profile=profile_data,
            profile_version="v1.0"
        )
        
        # 验证结果包含所有必需字段
        required_fields = [
            "embedding",
            "embedding_version",
            "profile_version",
            "profile_summary"
        ]
        
        for field in required_fields:
            assert field in result, (
                f"结果缺少必需字段 '{field}': {result.keys()}"
            )
        
        # 验证字段类型
        assert isinstance(result["embedding"], list), (
            f"embedding 字段类型错误: {type(result['embedding'])}"
        )
        assert isinstance(result["embedding_version"], str), (
            f"embedding_version 字段类型错误: {type(result['embedding_version'])}"
        )
        assert isinstance(result["profile_version"], str), (
            f"profile_version 字段类型错误: {type(result['profile_version'])}"
        )
        assert isinstance(result["profile_summary"], str), (
            f"profile_summary 字段类型错误: {type(result['profile_summary'])}"
        )
        
        # 验证 embedding 是非空列表
        assert len(result["embedding"]) > 0, (
            "embedding 向量为空"
        )
        
        # 验证版本字段非空
        assert result["embedding_version"] == "v2025_01"
        assert result["profile_version"] == "v1.0"
    
    @pytest.mark.property
    @given(
        text1=st.text(min_size=1, max_size=200),
        text2=st.text(min_size=1, max_size=200),
        profile_data=st.dictionaries(
            keys=st.text(min_size=1, max_size=20),
            values=st.one_of(
                st.none(),
                st.integers(min_value=0, max_value=100),
                st.text(min_size=1, max_size=50),
            ),
            min_size=1,
            max_size=5,
        ),
    )
    @pytest.mark.asyncio
    async def test_property_6_different_texts_produce_different_inputs(
        self,
        text1,
        text2,
        profile_data,
    ):
        """
        属性 6：不同文本产生不同的联合输入
        
        对于任何两个不同的文本和相同的用户画像，生成的联合输入必须不同。
        
        验证需求：4.3, 4.5
        """
        # 确保两个文本不同
        assume(text1 != text2)
        
        captured_inputs = []
        
        async def capture_embed_fn(input_text: str) -> list[float]:
            captured_inputs.append(input_text)
            return [0.6] * 128
        
        profile_builder = ProfileSummaryBuilder()
        embedding_manager = EmbeddingManager(
            embed_fn=capture_embed_fn,
            active_version="v2025_01",
            profile_builder=profile_builder
        )
        
        # 生成第一个联合 embedding
        await embedding_manager.generate_joint_embedding(
            text=text1,
            raw_profile=profile_data,
            profile_version="v1.0"
        )
        
        # 生成第二个联合 embedding
        await embedding_manager.generate_joint_embedding(
            text=text2,
            raw_profile=profile_data,
            profile_version="v1.0"
        )
        
        # 验证两次调用产生了不同的输入
        assert len(captured_inputs) == 2
        assert captured_inputs[0] != captured_inputs[1], (
            f"不同文本产生了相同的联合输入:\n"
            f"Text1: {text1}\n"
            f"Text2: {text2}\n"
            f"Input1: {captured_inputs[0]}\n"
            f"Input2: {captured_inputs[1]}"
        )
    
    @pytest.mark.property
    @given(
        text=st.text(min_size=1, max_size=200),
        profile1=st.dictionaries(
            keys=st.sampled_from(["age", "gender", "persona", "intimacy_stage"]),
            values=st.one_of(
                st.none(),
                st.integers(min_value=0, max_value=100),
                st.text(min_size=1, max_size=50),
            ),
            min_size=1,
            max_size=4,
        ),
        profile2=st.dictionaries(
            keys=st.sampled_from(["age", "gender", "persona", "intimacy_stage"]),
            values=st.one_of(
                st.none(),
                st.integers(min_value=0, max_value=100),
                st.text(min_size=1, max_size=50),
            ),
            min_size=1,
            max_size=4,
        ),
    )
    @pytest.mark.asyncio
    async def test_property_6_different_profiles_produce_different_inputs(
        self,
        text,
        profile1,
        profile2,
    ):
        """
        属性 6：不同画像产生不同的联合输入
        
        对于任何相同的文本和两个语义不同的用户画像，生成的联合输入必须不同。
        注意：如果两个画像的所有字段都是 None 或缺失，它们会产生相同的摘要（都是"未知"），
        这是正确的行为，因为它们在语义上是等价的。
        
        验证需求：4.3, 4.5
        """
        # 确保两个画像不同
        assume(profile1 != profile2)
        
        # 生成画像摘要来检查语义是否真的不同
        profile_builder = ProfileSummaryBuilder()
        summary1 = profile_builder.build(profile1, "v1.0")
        summary2 = profile_builder.build(profile2, "v1.0")
        
        # 如果两个画像产生相同的摘要（语义等价），跳过此测试
        # 例如：{'age': None} 和 {'gender': None} 都会产生所有字段为"未知"的摘要
        assume(summary1 != summary2)
        
        captured_inputs = []
        
        async def capture_embed_fn(input_text: str) -> list[float]:
            captured_inputs.append(input_text)
            return [0.7] * 128
        
        embedding_manager = EmbeddingManager(
            embed_fn=capture_embed_fn,
            active_version="v2025_01",
            profile_builder=profile_builder
        )
        
        # 生成第一个联合 embedding
        await embedding_manager.generate_joint_embedding(
            text=text,
            raw_profile=profile1,
            profile_version="v1.0"
        )
        
        # 生成第二个联合 embedding
        await embedding_manager.generate_joint_embedding(
            text=text,
            raw_profile=profile2,
            profile_version="v1.0"
        )
        
        # 验证两次调用产生了不同的输入
        assert len(captured_inputs) == 2
        assert captured_inputs[0] != captured_inputs[1], (
            f"语义不同的画像产生了相同的联合输入:\n"
            f"Profile1: {profile1}\n"
            f"Profile2: {profile2}\n"
            f"Summary1: {summary1}\n"
            f"Summary2: {summary2}\n"
            f"Input1: {captured_inputs[0]}\n"
            f"Input2: {captured_inputs[1]}"
        )
