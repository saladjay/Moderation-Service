"""规则引擎单元测试

测试 IntimacyChecker 的 _rule_based_score 方法的关键词匹配和边界情况。

验证需求：2.4 - 支持基于规则的亲密度特征提取
"""

import pytest
from moderation_service.plugins.intimacy import IntimacyChecker


class TestRuleEngine:
    """规则引擎测试套件"""
    
    @pytest.fixture
    def checker(self):
        """创建 IntimacyChecker 实例"""
        return IntimacyChecker(threshold=0.6)
    
    # ========== 边界情况测试 ==========
    
    def test_empty_text(self, checker):
        """测试空文本"""
        assert checker._rule_based_score("") is None
    
    def test_whitespace_only_text(self, checker):
        """测试只包含空白字符的文本"""
        assert checker._rule_based_score("   ") is None
        assert checker._rule_based_score("\t\n") is None
        assert checker._rule_based_score("  \t  \n  ") is None
    
    def test_none_text(self, checker):
        """测试 None 输入"""
        # 应该处理 None 而不抛出异常
        result = checker._rule_based_score(None)
        assert result is None
    
    def test_very_long_text(self, checker):
        """测试非常长的文本"""
        # 生成一个很长的文本
        long_text = "今天天气不错。" * 1000
        score = checker._rule_based_score(long_text)
        assert score is not None
        assert 0 <= score <= 1
    
    def test_special_characters(self, checker):
        """测试包含特殊字符的文本"""
        text = "你好！@#$%^&*()_+-=[]{}|;':\",./<>?"
        score = checker._rule_based_score(text)
        assert score is not None
        assert 0 <= score <= 1
    
    def test_unicode_characters(self, checker):
        """测试包含 Unicode 字符的文本"""
        text = "你好😊💕🌟"
        score = checker._rule_based_score(text)
        assert score is not None
        assert 0 <= score <= 1
    
    def test_mixed_case_sensitivity(self, checker):
        """测试大小写混合（中文不区分大小写，但英文应该不区分）"""
        # 中文关键词
        score1 = checker._rule_based_score("亲爱的")
        score2 = checker._rule_based_score("亲爱的")
        assert score1 == score2
        
        # 英文关键词（如果有）应该不区分大小写
        text_lower = "hello dear"
        text_upper = "HELLO DEAR"
        score_lower = checker._rule_based_score(text_lower)
        score_upper = checker._rule_based_score(text_upper)
        # 由于转换为小写，应该得到相同的结果
        assert score_lower == score_upper
    
    # ========== 高亲密度关键词测试 ==========
    
    def test_high_intimacy_single_keyword(self, checker):
        """测试单个高亲密度关键词"""
        keywords = [
            "亲爱的", "宝贝", "老婆", "老公", "亲亲", "抱抱",
            "想你", "爱你", "喜欢你", "爱死你了",
            "心肝", "甜心", "小可爱", "小宝贝",
            "一起睡", "同床", "拥抱", "亲吻",
            "我的", "专属", "只属于",
        ]
        
        for keyword in keywords:
            score = checker._rule_based_score(keyword)
            assert score is not None, f"关键词 '{keyword}' 返回 None"
            # 单个高亲密度关键词应该得到较高分数（基础分 0.2 + 0.15）
            assert score >= 0.35, f"关键词 '{keyword}' 得分过低: {score}"
    
    def test_high_intimacy_multiple_keywords(self, checker):
        """测试多个高亲密度关键词"""
        text = "亲爱的宝贝，我好想你，爱你"
        score = checker._rule_based_score(text)
        assert score is not None
        # 多个高亲密度关键词应该得到很高的分数
        assert score >= 0.6, f"多个高亲密度关键词得分过低: {score}"
    
    def test_high_intimacy_in_sentence(self, checker):
        """测试高亲密度关键词在句子中"""
        text = "我的亲爱的，今天想你了"
        score = checker._rule_based_score(text)
        assert score is not None
        assert score >= 0.4
    
    # ========== 中亲密度关键词测试 ==========
    
    def test_medium_intimacy_single_keyword(self, checker):
        """测试单个中亲密度关键词"""
        keywords = [
            "想念", "关心", "在乎", "担心",
            "陪你", "陪伴", "一起",
            "温柔", "体贴", "照顾",
            "开心", "快乐", "幸福",
            "特别", "重要", "珍惜",
        ]
        
        for keyword in keywords:
            score = checker._rule_based_score(keyword)
            assert score is not None, f"关键词 '{keyword}' 返回 None"
            # 单个中亲密度关键词应该得到中等分数（基础分 0.2 + 0.08）
            assert 0.25 <= score <= 0.5, f"关键词 '{keyword}' 得分异常: {score}"
    
    def test_medium_intimacy_multiple_keywords(self, checker):
        """测试多个中亲密度关键词"""
        text = "我很关心你，想陪伴你，珍惜你"
        score = checker._rule_based_score(text)
        assert score is not None
        # 多个中亲密度关键词应该得到中等偏高的分数
        assert 0.4 <= score <= 0.7
    
    # ========== 低亲密度关键词测试 ==========
    
    def test_low_intimacy_single_keyword(self, checker):
        """测试单个低亲密度关键词"""
        keywords = [
            "谢谢", "感谢", "不好意思",
            "朋友", "伙伴",
            "帮助", "支持",
        ]
        
        for keyword in keywords:
            score = checker._rule_based_score(keyword)
            assert score is not None, f"关键词 '{keyword}' 返回 None"
            # 单个低亲密度关键词应该得到较低分数（基础分 0.2 + 0.03）
            assert 0.2 <= score <= 0.35, f"关键词 '{keyword}' 得分异常: {score}"
    
    def test_low_intimacy_multiple_keywords(self, checker):
        """测试多个低亲密度关键词"""
        text = "谢谢你的帮助，朋友"
        score = checker._rule_based_score(text)
        assert score is not None
        # 多个低亲密度关键词应该得到较低的分数
        assert 0.2 <= score <= 0.4
    
    # ========== 中性文本测试 ==========
    
    def test_neutral_text_no_keywords(self, checker):
        """测试不包含任何关键词的中性文本"""
        neutral_texts = [
            "今天天气不错",
            "我去吃饭了",
            "明天见",
            "好的，知道了",
            "这个问题很有趣",
        ]
        
        for text in neutral_texts:
            score = checker._rule_based_score(text)
            assert score is not None, f"文本 '{text}' 返回 None"
            # 中性文本应该得到基础分（0.2）
            assert 0.15 <= score <= 0.3, f"文本 '{text}' 得分异常: {score}"
    
    # ========== 高亲密度模式测试 ==========
    
    def test_high_intimacy_pattern_matching(self, checker):
        """测试高亲密度正则表达式模式"""
        patterns = [
            "好想念你",
            "好想抱抱你",
            "我爱着你",
            "只爱你一个",
            "永远陪着你",
            "一辈子爱你",
        ]
        
        for text in patterns:
            score = checker._rule_based_score(text)
            assert score is not None, f"文本 '{text}' 返回 None"
            # 匹配模式的文本应该得到较高分数
            assert score >= 0.35, f"文本 '{text}' 得分过低: {score}"
    
    def test_pattern_with_spaces(self, checker):
        """测试模式中包含空格的情况"""
        text = "好想 你"
        score = checker._rule_based_score(text)
        assert score is not None
        # 应该能匹配 "好想.*你" 模式
        assert score >= 0.35
    
    def test_pattern_with_other_words(self, checker):
        """测试模式中间包含其他词的情况"""
        text = "好想好想见到你"
        score = checker._rule_based_score(text)
        assert score is not None
        # 应该能匹配 "好想.*你" 模式
        assert score >= 0.35
    
    # ========== 混合关键词测试 ==========
    
    def test_mixed_intimacy_levels(self, checker):
        """测试混合不同亲密度级别的关键词"""
        text = "谢谢你的关心，亲爱的"
        score = checker._rule_based_score(text)
        assert score is not None
        # 应该综合计算所有关键词
        # 低亲密度（谢谢）+ 中亲密度（关心）+ 高亲密度（亲爱的）
        assert score >= 0.4
    
    def test_repeated_keywords(self, checker):
        """测试重复的关键词"""
        text = "亲爱的亲爱的亲爱的"
        score = checker._rule_based_score(text)
        assert score is not None
        # 重复的关键词应该累加分数（但由于是子串匹配，可能只计数一次）
        assert score >= 0.35  # 至少应该匹配到一次高亲密度关键词
    
    # ========== 评分范围测试 ==========
    
    def test_score_never_exceeds_one(self, checker):
        """测试评分永远不超过 1.0"""
        # 构造一个包含大量高亲密度关键词的文本
        text = "亲爱的宝贝老婆，我好想你爱你喜欢你，心肝甜心小可爱，抱抱亲亲"
        score = checker._rule_based_score(text)
        assert score is not None
        assert score <= 1.0, f"评分超过 1.0: {score}"
    
    def test_score_never_below_zero(self, checker):
        """测试评分永远不低于 0.0"""
        # 即使是中性文本，评分也不应该低于 0
        text = "嗯"
        score = checker._rule_based_score(text)
        assert score is not None
        assert score >= 0.0, f"评分低于 0.0: {score}"
    
    # ========== 实际场景测试 ==========
    
    def test_casual_greeting(self, checker):
        """测试普通问候"""
        text = "你好，今天过得怎么样？"
        score = checker._rule_based_score(text)
        assert score is not None
        # 普通问候应该得到较低分数
        assert score < 0.4
    
    def test_friendly_conversation(self, checker):
        """测试友好对话"""
        text = "谢谢你的帮助，你真是个好朋友"
        score = checker._rule_based_score(text)
        assert score is not None
        # 友好对话应该得到中低分数
        assert 0.2 <= score <= 0.5
    
    def test_caring_message(self, checker):
        """测试关心的消息"""
        text = "我很关心你，希望你一切都好"
        score = checker._rule_based_score(text)
        assert score is not None
        # 关心的消息应该得到中低分数（关心是中亲密度关键词）
        assert 0.25 <= score <= 0.6
    
    def test_intimate_message(self, checker):
        """测试亲密的消息"""
        text = "亲爱的，我好想你，想抱抱你"
        score = checker._rule_based_score(text)
        assert score is not None
        # 亲密的消息应该得到高分数
        assert score >= 0.6
    
    def test_very_intimate_message(self, checker):
        """测试非常亲密的消息"""
        text = "老婆，我爱你，想和你一起睡，永远陪着你"
        score = checker._rule_based_score(text)
        assert score is not None
        # 非常亲密的消息应该得到很高分数
        assert score >= 0.7
    
    # ========== 关键词部分匹配测试 ==========
    
    def test_keyword_as_substring(self, checker):
        """测试关键词作为子串的情况"""
        # "想你" 应该在 "想你了" 中被匹配
        text = "我想你了"
        score = checker._rule_based_score(text)
        assert score is not None
        assert score >= 0.35  # 应该匹配到 "想你"
    
    def test_keyword_with_punctuation(self, checker):
        """测试关键词周围有标点符号的情况"""
        text = "亲爱的，你好吗？"
        score = checker._rule_based_score(text)
        assert score is not None
        assert score >= 0.35  # 应该匹配到 "亲爱的"
    
    # ========== 边界值测试 ==========
    
    def test_single_character(self, checker):
        """测试单个字符"""
        score = checker._rule_based_score("你")
        assert score is not None
        assert 0 <= score <= 1
    
    def test_two_characters(self, checker):
        """测试两个字符"""
        score = checker._rule_based_score("你好")
        assert score is not None
        assert 0 <= score <= 1
    
    def test_numbers_only(self, checker):
        """测试只包含数字的文本"""
        score = checker._rule_based_score("123456")
        assert score is not None
        assert 0 <= score <= 1
    
    def test_english_text(self, checker):
        """测试英文文本"""
        score = checker._rule_based_score("Hello, how are you?")
        assert score is not None
        assert 0 <= score <= 1
    
    def test_mixed_chinese_english(self, checker):
        """测试中英文混合"""
        text = "Hello 亲爱的，how are you 今天"
        score = checker._rule_based_score(text)
        assert score is not None
        # 应该能识别中文关键词
        assert score >= 0.35


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
