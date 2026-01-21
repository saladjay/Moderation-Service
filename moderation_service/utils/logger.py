"""日志工具模块 - 结构化日志支持"""

import logging
import sys
import json
from typing import Any, Dict, Optional
from datetime import datetime, timezone

from moderation_service.utils.config import settings


class StructuredFormatter(logging.Formatter):
    """结构化日志格式化器
    
    将日志输出为 JSON 格式，便于日志收集和分析。
    
    验证需求：10.1
    """
    
    def format(self, record: logging.LogRecord) -> str:
        """格式化日志记录为 JSON
        
        Args:
            record: 日志记录
            
        Returns:
            JSON 格式的日志字符串
        """
        log_data = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }
        
        # 添加额外的结构化字段
        if hasattr(record, "extra_fields"):
            log_data.update(record.extra_fields)
        
        # 添加异常信息
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)
        
        return json.dumps(log_data, ensure_ascii=False)


class StructuredLogger:
    """结构化日志记录器包装类
    
    提供便捷的结构化日志记录方法，支持附加额外字段。
    
    验证需求：10.1, 10.2, 10.3, 10.4
    """
    
    def __init__(self, logger: logging.Logger):
        """初始化结构化日志记录器
        
        Args:
            logger: 底层日志记录器
        """
        self._logger = logger
    
    def _log(
        self,
        level: int,
        message: str,
        extra_fields: Optional[Dict[str, Any]] = None,
        **kwargs
    ) -> None:
        """记录日志
        
        Args:
            level: 日志级别
            message: 日志消息
            extra_fields: 额外的结构化字段
            **kwargs: 传递给底层 logger 的其他参数
        """
        if extra_fields:
            # 创建一个新的 LogRecord 并附加额外字段
            extra = {"extra_fields": extra_fields}
            self._logger.log(level, message, extra=extra, **kwargs)
        else:
            self._logger.log(level, message, **kwargs)
    
    def debug(self, message: str, **fields) -> None:
        """记录 DEBUG 级别日志"""
        self._log(logging.DEBUG, message, fields if fields else None)
    
    def info(self, message: str, **fields) -> None:
        """记录 INFO 级别日志"""
        self._log(logging.INFO, message, fields if fields else None)
    
    def warning(self, message: str, **fields) -> None:
        """记录 WARNING 级别日志"""
        self._log(logging.WARNING, message, fields if fields else None)
    
    def error(self, message: str, **fields) -> None:
        """记录 ERROR 级别日志"""
        self._log(logging.ERROR, message, fields if fields else None)
    
    def critical(self, message: str, **fields) -> None:
        """记录 CRITICAL 级别日志"""
        self._log(logging.CRITICAL, message, fields if fields else None)
    
    def log_request(
        self,
        text: str,
        dimensions: list[str],
        context: Dict[str, Any],
        policy: str
    ) -> None:
        """记录审核请求
        
        验证需求：10.1 - 记录每次审核请求的完整输入
        
        Args:
            text: 待审核文本
            dimensions: 审核维度
            context: 上下文信息
            policy: 策略名称
        """
        self.info(
            "Moderation request received",
            text_length=len(text),
            text_preview=text[:100] if len(text) > 100 else text,
            dimensions=dimensions,
            policy=policy,
            profile_version=context.get("profile_version"),
            has_profile=bool(context.get("profile")),
        )
    
    def log_response(
        self,
        decision: Dict[str, Any],
        results: Dict[str, Any],
        duration_ms: float
    ) -> None:
        """记录审核响应
        
        验证需求：10.1 - 记录每次审核请求的完整输出
        
        Args:
            decision: 最终决策
            results: 各维度审核结果
            duration_ms: 处理耗时（毫秒）
        """
        self.info(
            "Moderation response generated",
            final_decision=decision.get("final"),
            triggered_by=decision.get("by"),
            dimensions=list(results.keys()),
            duration_ms=duration_ms,
            results_summary={
                dim: {
                    "label": res.get("label"),
                    "score": res.get("score"),
                    "source": res.get("extra", {}).get("source"),
                }
                for dim, res in results.items()
            },
        )
    
    def log_vector_retrieval(
        self,
        dimension: str,
        hit: bool,
        similarity: Optional[float] = None,
        duration_ms: Optional[float] = None
    ) -> None:
        """记录向量检索结果
        
        验证需求：10.2 - 记录向量检索的命中率和相似度分布
        
        Args:
            dimension: 审核维度
            hit: 是否命中
            similarity: 相似度（如果命中）
            duration_ms: 检索耗时（毫秒）
        """
        self.info(
            "Vector retrieval completed",
            dimension=dimension,
            hit=hit,
            similarity=similarity,
            duration_ms=duration_ms,
        )
    
    def log_cache_access(
        self,
        dimension: str,
        hit: bool,
        key: Optional[str] = None
    ) -> None:
        """记录缓存访问
        
        验证需求：10.4 - 记录缓存命中率
        
        Args:
            dimension: 审核维度
            hit: 是否命中
            key: 缓存键（可选）
        """
        self.info(
            "Cache access",
            dimension=dimension,
            hit=hit,
            cache_key=key[:16] if key else None,  # 只记录前 16 个字符
        )
    
    def log_third_party_call(
        self,
        dimension: str,
        provider: str,
        success: bool,
        duration_ms: Optional[float] = None,
        error: Optional[str] = None
    ) -> None:
        """记录第三方 API 调用
        
        验证需求：10.3 - 记录第三方 API 调用次数和响应时间
        
        Args:
            dimension: 审核维度
            provider: 提供商名称
            success: 是否成功
            duration_ms: 调用耗时（毫秒）
            error: 错误信息（如果失败）
        """
        self.info(
            "Third-party API call",
            dimension=dimension,
            provider=provider,
            success=success,
            duration_ms=duration_ms,
            error=error,
        )
    
    def log_performance(
        self,
        operation: str,
        duration_ms: float,
        **metrics
    ) -> None:
        """记录性能指标
        
        验证需求：10.1 - 记录性能指标
        
        Args:
            operation: 操作名称
            duration_ms: 耗时（毫秒）
            **metrics: 其他性能指标
        """
        self.info(
            f"Performance: {operation}",
            operation=operation,
            duration_ms=duration_ms,
            **metrics,
        )


def setup_logger(
    name: str, 
    level: str | None = None, 
    format_string: str | None = None,
    structured: bool = False
) -> logging.Logger:
    """
    设置日志记录器

    Args:
        name: 日志记录器名称
        level: 日志级别，默认使用配置中的级别
        format_string: 日志格式字符串（仅在非结构化模式下使用）
        structured: 是否使用结构化日志格式

    Returns:
        配置好的日志记录器
    """
    logger = logging.getLogger(name)

    # 设置日志级别
    log_level = level or settings.log_level
    logger.setLevel(getattr(logging, log_level.upper()))

    # 避免重复添加 handler
    if not logger.handlers:
        # 创建控制台 handler
        handler = logging.StreamHandler(sys.stdout)
        handler.setLevel(getattr(logging, log_level.upper()))

        # 设置格式
        if structured:
            formatter = StructuredFormatter()
        else:
            if format_string is None:
                format_string = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
            formatter = logging.Formatter(format_string)
        
        handler.setFormatter(formatter)
        logger.addHandler(handler)

    return logger


def get_structured_logger(name: str = "moderation_service") -> StructuredLogger:
    """获取结构化日志记录器
    
    Args:
        name: 日志记录器名称
        
    Returns:
        结构化日志记录器
    """
    logger = setup_logger(name, structured=True)
    return StructuredLogger(logger)


# 默认日志记录器
logger = setup_logger("moderation_service")

# 默认结构化日志记录器
structured_logger = get_structured_logger("moderation_service")
