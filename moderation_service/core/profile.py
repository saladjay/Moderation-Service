"""用户画像管理模块"""

import logging
import re
from typing import Any, Callable, Awaitable

logger = logging.getLogger(__name__)


class ProfileSummaryBuilder:
    """
    用户画像摘要生成器
    
    支持版本化模板，将结构化的用户画像转换为自然语言摘要。
    用于生成联合 embedding 时的画像描述部分。
    """
    
    # 版本化模板
    TEMPLATES = {
        "v1.0": """
年龄:{age}
性别:{gender}
人设:{persona}
亲密阶段:{intimacy_stage}
""",
        "v2.0": """
年龄:{age}
性别:{gender}
人设:{persona}
亲密阶段:{intimacy_stage}
沟通风格:{chat_style}
依恋类型:{attachment}
"""
    }
    
    def build(
        self, 
        raw_profile: dict[str, Any], 
        profile_version: str
    ) -> str:
        """
        根据版本生成用户画像摘要
        
        实现需求 5.7: 处理画像版本不匹配
        
        降级策略：
        - 如果请求的版本不存在，使用最新可用版本
        - 如果所有版本都失败，返回最小化摘要
        
        Args:
            raw_profile: 原始画像 JSON 字典
            profile_version: 画像版本号，如 "v1.0", "v2.0"
            
        Returns:
            自然语言摘要字符串
        """
        template = self.TEMPLATES.get(profile_version)
        
        # 降级策略：版本不存在时使用最新版本
        if not template:
            logger.warning(
                f"Profile version {profile_version} not found, using fallback",
                extra={
                    "requested_version": profile_version,
                    "available_versions": list(self.TEMPLATES.keys()),
                    "degradation_mode": "profile_version_mismatch"
                }
            )
            
            # 使用最新版本（按版本号排序取最后一个）
            available_versions = sorted(self.TEMPLATES.keys())
            if available_versions:
                fallback_version = available_versions[-1]
                template = self.TEMPLATES[fallback_version]
                logger.info(f"Using fallback version: {fallback_version}")
            else:
                # 如果没有任何模板，返回最小化摘要
                return self._build_minimal_summary(raw_profile)
        
        try:
            # 提取模板中的字段名
            fields = self._extract_fields(template)
            
            # 安全获取字段值
            values = {
                field: self._safe_get(raw_profile, field) 
                for field in fields
            }
            
            # 格式化模板
            return template.format(**values).strip()
        except Exception as e:
            # 如果格式化失败，返回最小化摘要
            logger.error(
                f"Failed to format profile summary: {e}, using minimal summary"
            )
            return self._build_minimal_summary(raw_profile)
    
    def _extract_fields(self, template: str) -> list[str]:
        """
        从模板中提取字段名
        
        Args:
            template: 模板字符串
            
        Returns:
            字段名列表
        """
        # 使用正则表达式提取 {field_name} 格式的字段
        pattern = r'\{(\w+)\}'
        matches = re.findall(pattern, template)
        return matches
    
    def _safe_get(self, profile: dict[str, Any], key: str) -> str:
        """
        安全获取字段值，处理缺失字段
        
        Args:
            profile: 用户画像字典
            key: 字段名
            
        Returns:
            字段值的字符串表示，缺失时返回 "未知"
        """
        value = profile.get(key)
        
        # 处理 None 值
        if value is None:
            return "未知"
        
        # 处理列表类型
        if isinstance(value, list):
            return ",".join(map(str, value))
        
        # 处理其他类型
        return str(value)
    
    def _build_minimal_summary(self, raw_profile: dict[str, Any]) -> str:
        """
        构建最小化的画像摘要
        
        当所有版本都失败时的最后降级方案。
        
        Args:
            raw_profile: 原始画像字典
            
        Returns:
            最小化的摘要字符串
        """
        # 提取最基本的字段
        age = raw_profile.get("age", "未知")
        gender = raw_profile.get("gender", "未知")
        
        return f"年龄:{age}\n性别:{gender}"



class EmbeddingManager:
    """
    Embedding 生成与版本管理
    
    负责生成文本和用户画像的联合 embedding，并管理 embedding 版本。
    支持版本化的 embedding 模型和用户画像模板。
    """
    
    def __init__(
        self,
        embed_fn: Callable[[str], Awaitable[list[float]]],
        active_version: str,
        profile_builder: ProfileSummaryBuilder
    ):
        """
        初始化 EmbeddingManager
        
        Args:
            embed_fn: 异步 embedding 生成函数，接收文本返回向量
            active_version: 当前激活的 embedding 版本，如 "v2025_01"
            profile_builder: 用户画像摘要生成器实例
        """
        self.embed_fn = embed_fn
        self.active_version = active_version
        self.profile_builder = profile_builder
    
    async def generate_joint_embedding(
        self,
        text: str,
        raw_profile: dict[str, Any],
        profile_version: str
    ) -> dict[str, Any]:
        """
        生成文本 + 用户画像的联合 embedding
        
        将文本和用户画像摘要拼接后生成联合向量，用于向量检索时
        同时考虑文本语义和用户画像特征。
        
        降级策略：
        - 画像摘要生成失败：使用最小化摘要
        - Embedding 生成失败：抛出异常，由调用方处理
        
        Args:
            text: 待审核的文本内容
            raw_profile: 用户画像原始 JSON 字典
            profile_version: 用户画像版本号，如 "v1.0", "v2.0"
            
        Returns:
            包含以下字段的字典：
            - embedding: 联合向量 (List[float])
            - embedding_version: 当前 embedding 版本
            - profile_version: 用户画像版本
            - profile_summary: 生成的画像摘要文本
            
        Raises:
            Exception: 当 embedding 生成失败时
        """
        try:
            # 生成用户画像摘要（内部已有降级策略）
            profile_summary = self.profile_builder.build(
                raw_profile, 
                profile_version
            )
        except Exception as e:
            # 如果画像摘要生成完全失败，记录错误并抛出
            logger.error(
                f"Failed to build profile summary: {e}",
                extra={"degradation_mode": "profile_summary_failed"}
            )
            raise
        
        try:
            # 拼接文本和画像摘要作为联合输入
            joint_input = f"""句子: {text}
用户画像描述:
{profile_summary}"""
            
            # 生成 embedding
            embedding = await self.embed_fn(joint_input)
            
            return {
                "embedding": embedding,
                "embedding_version": self.active_version,
                "profile_version": profile_version,
                "profile_summary": profile_summary
            }
        except Exception as e:
            # Embedding 生成失败，记录错误并抛出
            logger.error(
                f"Failed to generate embedding: {e}",
                extra={
                    "text_length": len(text),
                    "profile_summary_length": len(profile_summary),
                    "degradation_mode": "embedding_generation_failed"
                }
            )
            raise
