"""ProfileSummaryBuilder 单元测试"""

import pytest

from moderation_service.core.profile import ProfileSummaryBuilder


class TestProfileSummaryBuilder:
    """ProfileSummaryBuilder 测试类"""
    
    def test_build_v1_profile_with_all_fields(self):
        """测试 v1.0 版本画像，所有字段都存在"""
        builder = ProfileSummaryBuilder()
        
        raw_profile = {
            "age": 25,
            "gender": "女",
            "persona": "温柔体贴的女友",
            "intimacy_stage": 3
        }
        
        summary = builder.build(raw_profile, "v1.0")
        
        assert "年龄:25" in summary
        assert "性别:女" in summary
        assert "人设:温柔体贴的女友" in summary
        assert "亲密阶段:3" in summary
    
    def test_build_v2_profile_with_all_fields(self):
        """测试 v2.0 版本画像，所有字段都存在"""
        builder = ProfileSummaryBuilder()
        
        raw_profile = {
            "age": 28,
            "gender": "男",
            "persona": "幽默风趣的朋友",
            "intimacy_stage": 2,
            "chat_style": "轻松幽默",
            "attachment": "安全型"
        }
        
        summary = builder.build(raw_profile, "v2.0")
        
        assert "年龄:28" in summary
        assert "性别:男" in summary
        assert "人设:幽默风趣的朋友" in summary
        assert "亲密阶段:2" in summary
        assert "沟通风格:轻松幽默" in summary
        assert "依恋类型:安全型" in summary
    
    def test_build_with_missing_fields(self):
        """测试缺失字段时使用默认值"""
        builder = ProfileSummaryBuilder()
        
        raw_profile = {
            "age": 30,
            "gender": "女"
            # persona 和 intimacy_stage 缺失
        }
        
        summary = builder.build(raw_profile, "v1.0")
        
        assert "年龄:30" in summary
        assert "性别:女" in summary
        assert "人设:未知" in summary
        assert "亲密阶段:未知" in summary
    
    def test_build_with_list_field(self):
        """测试列表类型字段的处理"""
        builder = ProfileSummaryBuilder()
        
        raw_profile = {
            "age": 25,
            "gender": "女",
            "persona": ["温柔", "体贴", "善良"],
            "intimacy_stage": 3
        }
        
        summary = builder.build(raw_profile, "v1.0")
        
        assert "人设:温柔,体贴,善良" in summary
    
    def test_build_with_none_value(self):
        """测试 None 值的处理"""
        builder = ProfileSummaryBuilder()
        
        raw_profile = {
            "age": None,
            "gender": "女",
            "persona": "温柔体贴的女友",
            "intimacy_stage": 3
        }
        
        summary = builder.build(raw_profile, "v1.0")
        
        assert "年龄:未知" in summary
    
    def test_build_with_unknown_version(self):
        """测试未知版本号时抛出异常"""
        builder = ProfileSummaryBuilder()
        
        raw_profile = {
            "age": 25,
            "gender": "女",
            "persona": "温柔",
            "intimacy_stage": 3
        }
        
        # 现在应该降级到可用版本而不是抛出异常
        result = builder.build(raw_profile, "v99.0")
        
        # 应该成功生成摘要（使用降级版本）
        assert result is not None
        assert "年龄:25" in result
        assert "性别:女" in result
    
    def test_safe_get_with_existing_field(self):
        """测试 _safe_get 方法获取存在的字段"""
        builder = ProfileSummaryBuilder()
        
        profile = {"name": "Alice", "age": 25}
        
        assert builder._safe_get(profile, "name") == "Alice"
        assert builder._safe_get(profile, "age") == "25"
    
    def test_safe_get_with_missing_field(self):
        """测试 _safe_get 方法获取缺失的字段"""
        builder = ProfileSummaryBuilder()
        
        profile = {"name": "Alice"}
        
        assert builder._safe_get(profile, "age") == "未知"
    
    def test_extract_fields(self):
        """测试 _extract_fields 方法提取模板字段"""
        builder = ProfileSummaryBuilder()
        
        template = "年龄:{age}\n性别:{gender}\n人设:{persona}"
        fields = builder._extract_fields(template)
        
        assert fields == ["age", "gender", "persona"]
    
    def test_backward_compatibility_v1_to_v2(self):
        """测试向后兼容性：v1.0 画像在 v2.0 模板中的处理"""
        builder = ProfileSummaryBuilder()
        
        # v1.0 画像（缺少 v2.0 的新字段）
        raw_profile = {
            "age": 25,
            "gender": "女",
            "persona": "温柔体贴的女友",
            "intimacy_stage": 3
            # 缺少 chat_style 和 attachment
        }
        
        # 使用 v2.0 模板
        summary = builder.build(raw_profile, "v2.0")
        
        # 老字段应该正常显示
        assert "年龄:25" in summary
        assert "性别:女" in summary
        assert "人设:温柔体贴的女友" in summary
        assert "亲密阶段:3" in summary
        
        # 新字段应该显示为"未知"
        assert "沟通风格:未知" in summary
        assert "依恋类型:未知" in summary
