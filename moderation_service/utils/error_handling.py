"""错误处理与降级策略

实现需求 2.6, 5.7:
- 2.6: 第三方 API 失败回退
- 5.7: 画像版本不匹配处理

提供统一的错误处理和降级策略，确保系统在各种异常情况下仍能提供服务。
"""

import logging
from typing import Any, Optional, Callable, Awaitable
from functools import wraps

logger = logging.getLogger(__name__)


class DegradationMode:
    """降级模式枚举"""
    VECTOR_STORE_UNAVAILABLE = "vector_store_unavailable"
    CACHE_UNAVAILABLE = "cache_unavailable"
    THIRD_PARTY_API_FAILED = "third_party_api_failed"
    PROFILE_VERSION_MISMATCH = "profile_version_mismatch"
    EMBEDDING_GENERATION_FAILED = "embedding_generation_failed"


class ErrorHandler:
    """
    统一错误处理器
    
    提供各种组件的错误处理和降级策略。
    """
    
    @staticmethod
    async def handle_vector_store_error(
        error: Exception,
        operation: str,
        fallback_value: Any = None
    ) -> Any:
        """
        处理向量库错误
        
        降级策略：
        - 记录错误日志
        - 返回 fallback_value（通常为 None 或空列表）
        - 不中断审核流程
        
        Args:
            error: 捕获的异常
            operation: 操作名称（search/insert）
            fallback_value: 降级返回值
            
        Returns:
            fallback_value
        """
        logger.error(
            f"Vector store {operation} failed: {error}",
            extra={
                "error_type": type(error).__name__,
                "operation": operation,
                "degradation_mode": DegradationMode.VECTOR_STORE_UNAVAILABLE
            }
        )
        
        return fallback_value
    
    @staticmethod
    async def handle_cache_error(
        error: Exception,
        operation: str,
        fallback_value: Any = None
    ) -> Any:
        """
        处理缓存错误
        
        降级策略：
        - 记录错误日志
        - 返回 fallback_value（通常为 None）
        - 不中断审核流程
        - 缓存不可用时直接调用原始服务
        
        Args:
            error: 捕获的异常
            operation: 操作名称（get/set）
            fallback_value: 降级返回值
            
        Returns:
            fallback_value
        """
        logger.warning(
            f"Cache {operation} failed: {error}",
            extra={
                "error_type": type(error).__name__,
                "operation": operation,
                "degradation_mode": DegradationMode.CACHE_UNAVAILABLE
            }
        )
        
        return fallback_value
    
    @staticmethod
    async def handle_third_party_api_error(
        error: Exception,
        provider: str,
        fallback_score: Optional[float] = None
    ) -> Optional[float]:
        """
        处理第三方 API 错误
        
        降级策略：
        - 记录错误日志
        - 返回 None，让评分融合逻辑使用其他来源
        - 如果提供了 fallback_score，使用该值
        
        实现需求 2.6: 第三方 API 失败回退
        
        Args:
            error: 捕获的异常
            provider: 第三方服务提供商名称
            fallback_score: 可选的降级评分
            
        Returns:
            fallback_score 或 None
        """
        logger.warning(
            f"Third-party API call failed: provider={provider}, error={error}",
            extra={
                "error_type": type(error).__name__,
                "provider": provider,
                "degradation_mode": DegradationMode.THIRD_PARTY_API_FAILED
            }
        )
        
        return fallback_score
    
    @staticmethod
    def handle_profile_version_mismatch(
        profile_version: str,
        available_versions: list[str],
        fallback_version: str = "v1.0"
    ) -> str:
        """
        处理画像版本不匹配
        
        降级策略：
        - 记录警告日志
        - 使用最新可用版本或指定的 fallback_version
        - 继续处理请求
        
        实现需求 5.7: 画像版本不匹配处理
        
        Args:
            profile_version: 请求的画像版本
            available_versions: 可用的画像版本列表
            fallback_version: 降级使用的版本
            
        Returns:
            实际使用的画像版本
        """
        logger.warning(
            f"Profile version mismatch: requested={profile_version}, "
            f"available={available_versions}, using fallback={fallback_version}",
            extra={
                "requested_version": profile_version,
                "available_versions": available_versions,
                "fallback_version": fallback_version,
                "degradation_mode": DegradationMode.PROFILE_VERSION_MISMATCH
            }
        )
        
        # 如果 fallback_version 也不可用，使用第一个可用版本
        if fallback_version not in available_versions and available_versions:
            fallback_version = available_versions[0]
            logger.warning(
                f"Fallback version not available, using {fallback_version}"
            )
        
        return fallback_version
    
    @staticmethod
    async def handle_embedding_generation_error(
        error: Exception,
        text: str,
        profile: dict[str, Any]
    ) -> None:
        """
        处理 Embedding 生成错误
        
        降级策略：
        - 记录错误日志
        - 跳过向量检索和存储
        - 使用规则引擎或第三方 API 继续审核
        
        Args:
            error: 捕获的异常
            text: 待审核文本
            profile: 用户画像
        """
        logger.error(
            f"Embedding generation failed: {error}",
            extra={
                "error_type": type(error).__name__,
                "text_length": len(text),
                "profile_keys": list(profile.keys()),
                "degradation_mode": DegradationMode.EMBEDDING_GENERATION_FAILED
            }
        )


def with_vector_store_fallback(fallback_value: Any = None):
    """
    向量库操作装饰器，提供自动降级
    
    用法:
        @with_vector_store_fallback(fallback_value=[])
        async def search_vectors(...):
            ...
    
    Args:
        fallback_value: 降级返回值
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                operation = func.__name__
                return await ErrorHandler.handle_vector_store_error(
                    error=e,
                    operation=operation,
                    fallback_value=fallback_value
                )
        return wrapper
    return decorator


def with_cache_fallback(fallback_value: Any = None):
    """
    缓存操作装饰器，提供自动降级
    
    用法:
        @with_cache_fallback(fallback_value=None)
        async def get_from_cache(...):
            ...
    
    Args:
        fallback_value: 降级返回值
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                operation = func.__name__
                return await ErrorHandler.handle_cache_error(
                    error=e,
                    operation=operation,
                    fallback_value=fallback_value
                )
        return wrapper
    return decorator


def with_third_party_fallback(provider: str, fallback_score: Optional[float] = None):
    """
    第三方 API 调用装饰器，提供自动降级
    
    用法:
        @with_third_party_fallback(provider="openai", fallback_score=None)
        async def call_third_party_api(...):
            ...
    
    Args:
        provider: 第三方服务提供商名称
        fallback_score: 可选的降级评分
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                return await ErrorHandler.handle_third_party_api_error(
                    error=e,
                    provider=provider,
                    fallback_score=fallback_score
                )
        return wrapper
    return decorator


class SafeProfileSummaryBuilder:
    """
    安全的用户画像摘要生成器
    
    在原有 ProfileSummaryBuilder 基础上增加错误处理和版本兼容性。
    """
    
    def __init__(self, base_builder):
        """
        初始化安全的画像摘要生成器
        
        Args:
            base_builder: 原始的 ProfileSummaryBuilder 实例
        """
        self.base_builder = base_builder
    
    def build(
        self,
        raw_profile: dict[str, Any],
        profile_version: str
    ) -> str:
        """
        安全地生成用户画像摘要
        
        实现需求 5.7: 处理画像版本不匹配
        
        Args:
            raw_profile: 原始画像 JSON 字典
            profile_version: 画像版本号
            
        Returns:
            自然语言摘要字符串
        """
        try:
            # 尝试使用请求的版本
            return self.base_builder.build(raw_profile, profile_version)
        except ValueError as e:
            # 版本不存在，使用降级策略
            available_versions = list(self.base_builder.TEMPLATES.keys())
            fallback_version = ErrorHandler.handle_profile_version_mismatch(
                profile_version=profile_version,
                available_versions=available_versions,
                fallback_version="v1.0"
            )
            
            # 使用降级版本重试
            try:
                return self.base_builder.build(raw_profile, fallback_version)
            except Exception as retry_error:
                # 如果降级版本也失败，返回最小化摘要
                logger.error(
                    f"Failed to build profile summary even with fallback: {retry_error}"
                )
                return self._build_minimal_summary(raw_profile)
    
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


class SafeEmbeddingManager:
    """
    安全的 Embedding 管理器
    
    在原有 EmbeddingManager 基础上增加错误处理。
    """
    
    def __init__(self, base_manager):
        """
        初始化安全的 Embedding 管理器
        
        Args:
            base_manager: 原始的 EmbeddingManager 实例
        """
        self.base_manager = base_manager
    
    async def generate_joint_embedding(
        self,
        text: str,
        raw_profile: dict[str, Any],
        profile_version: str
    ) -> Optional[dict[str, Any]]:
        """
        安全地生成联合 embedding
        
        Args:
            text: 待审核文本
            raw_profile: 用户画像
            profile_version: 画像版本
            
        Returns:
            包含 embedding 的字典，失败时返回 None
        """
        try:
            return await self.base_manager.generate_joint_embedding(
                text=text,
                raw_profile=raw_profile,
                profile_version=profile_version
            )
        except Exception as e:
            await ErrorHandler.handle_embedding_generation_error(
                error=e,
                text=text,
                profile=raw_profile
            )
            return None


class ResilientIntimacyChecker:
    """
    弹性的亲密度审核插件
    
    在原有 IntimacyChecker 基础上增加全面的错误处理和降级策略。
    """
    
    def __init__(self, base_checker):
        """
        初始化弹性审核插件
        
        Args:
            base_checker: 原始的 IntimacyChecker 实例
        """
        self.base_checker = base_checker
    
    async def check(
        self,
        text: str,
        context: dict[str, Any]
    ) -> dict[str, Any]:
        """
        执行弹性的亲密度审核
        
        实现完整的降级策略：
        1. 向量库不可用 -> 跳过检索，直接计算
        2. 缓存不可用 -> 跳过缓存，直接调用 API
        3. 第三方 API 失败 -> 使用规则引擎
        4. 画像版本不匹配 -> 使用降级版本
        
        Args:
            text: 待审核文本
            context: 上下文信息
            
        Returns:
            审核结果字典
        """
        degradation_info = []
        
        # 步骤 1: 尝试向量检索（带降级）
        retrieved = None
        if self.base_checker.vector_store and self.base_checker.embedding_manager:
            try:
                retrieved = await self.base_checker._retrieve_similar(text, context)
                if retrieved and retrieved["similarity"] >= self.base_checker.retrieval_threshold:
                    result = self.base_checker._format_retrieved_result(retrieved)
                    result["extra"]["degradation"] = degradation_info
                    return result
            except Exception as e:
                degradation_info.append({
                    "component": "vector_store",
                    "error": str(e),
                    "action": "skipped_retrieval"
                })
                logger.warning(f"Vector retrieval failed, continuing without it: {e}")
        
        # 步骤 2: 计算评分（带降级）
        rule_score = None
        try:
            rule_score = self.base_checker._rule_based_score(text)
        except Exception as e:
            degradation_info.append({
                "component": "rule_engine",
                "error": str(e),
                "action": "rule_score_unavailable"
            })
            logger.warning(f"Rule-based scoring failed: {e}")
        
        local_score = None
        try:
            local_score = await self.base_checker._local_model_score(text, context)
        except Exception as e:
            degradation_info.append({
                "component": "local_model",
                "error": str(e),
                "action": "local_score_unavailable"
            })
            logger.warning(f"Local model scoring failed: {e}")
        
        third_score = None
        try:
            third_score = await self.base_checker._third_party_score(text, context)
        except Exception as e:
            degradation_info.append({
                "component": "third_party_api",
                "error": str(e),
                "action": "third_party_score_unavailable"
            })
            logger.warning(f"Third-party scoring failed: {e}")
        
        # 步骤 3: 融合评分
        try:
            final_score = self.base_checker._fuse_scores(rule_score, local_score, third_score)
        except Exception as e:
            # 如果融合失败，使用中性评分
            degradation_info.append({
                "component": "score_fusion",
                "error": str(e),
                "action": "using_neutral_score"
            })
            logger.error(f"Score fusion failed, using neutral score: {e}")
            final_score = 0.5
        
        # 步骤 4: 生成结果
        result = {
            "score": final_score,
            "label": self.base_checker._score_to_label(final_score),
            "reason": f"intimacy_score={final_score:.2f}",
            "extra": {
                "rule": rule_score,
                "local": local_score,
                "third": third_score,
                "source": "computed",
                "confidence": self.base_checker._calculate_confidence(
                    rule_score, local_score, third_score
                ),
                "degradation": degradation_info
            }
        }
        
        # 步骤 5: 尝试存入向量库（带降级）
        if self.base_checker.vector_store and self.base_checker.embedding_manager:
            try:
                await self.base_checker._store_sample(text, context, result)
            except Exception as e:
                degradation_info.append({
                    "component": "vector_store",
                    "error": str(e),
                    "action": "storage_failed"
                })
                logger.warning(f"Failed to store sample, continuing: {e}")
        
        return result
