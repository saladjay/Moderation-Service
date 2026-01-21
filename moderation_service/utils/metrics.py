"""指标收集模块

提供审核服务的性能和业务指标收集功能。

验证需求：10.2, 10.3, 10.4
"""

from typing import Dict, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime, timezone
import threading


@dataclass
class MetricSnapshot:
    """指标快照
    
    记录某个时间点的指标状态。
    """
    timestamp: datetime
    total_requests: int = 0
    
    # 向量检索指标
    vector_retrieval_attempts: int = 0
    vector_retrieval_hits: int = 0
    vector_retrieval_total_similarity: float = 0.0
    vector_retrieval_total_duration_ms: float = 0.0
    
    # 缓存指标
    cache_attempts: int = 0
    cache_hits: int = 0
    
    # 第三方 API 指标
    third_party_calls: int = 0
    third_party_successes: int = 0
    third_party_failures: int = 0
    third_party_total_duration_ms: float = 0.0
    
    # 决策指标
    decisions_pass: int = 0
    decisions_warn: int = 0
    decisions_rewrite: int = 0
    decisions_reject: int = 0
    
    # 性能指标
    total_duration_ms: float = 0.0
    
    @property
    def vector_hit_rate(self) -> float:
        """向量检索命中率"""
        if self.vector_retrieval_attempts == 0:
            return 0.0
        return self.vector_retrieval_hits / self.vector_retrieval_attempts
    
    @property
    def cache_hit_rate(self) -> float:
        """缓存命中率"""
        if self.cache_attempts == 0:
            return 0.0
        return self.cache_hits / self.cache_attempts
    
    @property
    def third_party_success_rate(self) -> float:
        """第三方 API 成功率"""
        if self.third_party_calls == 0:
            return 0.0
        return self.third_party_successes / self.third_party_calls
    
    @property
    def avg_vector_similarity(self) -> float:
        """平均向量相似度"""
        if self.vector_retrieval_hits == 0:
            return 0.0
        return self.vector_retrieval_total_similarity / self.vector_retrieval_hits
    
    @property
    def avg_vector_duration_ms(self) -> float:
        """平均向量检索耗时"""
        if self.vector_retrieval_attempts == 0:
            return 0.0
        return self.vector_retrieval_total_duration_ms / self.vector_retrieval_attempts
    
    @property
    def avg_third_party_duration_ms(self) -> float:
        """平均第三方 API 调用耗时"""
        if self.third_party_calls == 0:
            return 0.0
        return self.third_party_total_duration_ms / self.third_party_calls
    
    @property
    def avg_request_duration_ms(self) -> float:
        """平均请求处理耗时"""
        if self.total_requests == 0:
            return 0.0
        return self.total_duration_ms / self.total_requests
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式
        
        Returns:
            包含所有指标的字典
        """
        return {
            "timestamp": self.timestamp.isoformat(),
            "total_requests": self.total_requests,
            
            # 向量检索指标
            "vector_retrieval": {
                "attempts": self.vector_retrieval_attempts,
                "hits": self.vector_retrieval_hits,
                "hit_rate": round(self.vector_hit_rate, 4),
                "avg_similarity": round(self.avg_vector_similarity, 4),
                "avg_duration_ms": round(self.avg_vector_duration_ms, 2),
            },
            
            # 缓存指标
            "cache": {
                "attempts": self.cache_attempts,
                "hits": self.cache_hits,
                "hit_rate": round(self.cache_hit_rate, 4),
            },
            
            # 第三方 API 指标
            "third_party": {
                "calls": self.third_party_calls,
                "successes": self.third_party_successes,
                "failures": self.third_party_failures,
                "success_rate": round(self.third_party_success_rate, 4),
                "avg_duration_ms": round(self.avg_third_party_duration_ms, 2),
            },
            
            # 决策指标
            "decisions": {
                "pass": self.decisions_pass,
                "warn": self.decisions_warn,
                "rewrite": self.decisions_rewrite,
                "reject": self.decisions_reject,
            },
            
            # 性能指标
            "performance": {
                "avg_request_duration_ms": round(self.avg_request_duration_ms, 2),
            },
        }


class MetricsCollector:
    """指标收集器
    
    线程安全的指标收集器，用于统计审核服务的各项指标。
    
    验证需求：10.2, 10.3, 10.4
    """
    
    def __init__(self):
        """初始化指标收集器"""
        self._lock = threading.Lock()
        self._metrics = MetricSnapshot(timestamp=datetime.now(timezone.utc))
        self._start_time = datetime.now(timezone.utc)
    
    def record_request(self, duration_ms: float) -> None:
        """记录审核请求
        
        Args:
            duration_ms: 请求处理耗时（毫秒）
        """
        with self._lock:
            self._metrics.total_requests += 1
            self._metrics.total_duration_ms += duration_ms
    
    def record_vector_retrieval(
        self,
        hit: bool,
        similarity: Optional[float] = None,
        duration_ms: Optional[float] = None
    ) -> None:
        """记录向量检索
        
        验证需求：10.2 - 记录向量检索的命中率和相似度分布
        
        Args:
            hit: 是否命中
            similarity: 相似度（如果命中）
            duration_ms: 检索耗时（毫秒）
        """
        with self._lock:
            self._metrics.vector_retrieval_attempts += 1
            
            if hit:
                self._metrics.vector_retrieval_hits += 1
                if similarity is not None:
                    self._metrics.vector_retrieval_total_similarity += similarity
            
            if duration_ms is not None:
                self._metrics.vector_retrieval_total_duration_ms += duration_ms
    
    def record_cache_access(self, hit: bool) -> None:
        """记录缓存访问
        
        验证需求：10.4 - 记录缓存命中率
        
        Args:
            hit: 是否命中
        """
        with self._lock:
            self._metrics.cache_attempts += 1
            if hit:
                self._metrics.cache_hits += 1
    
    def record_third_party_call(
        self,
        success: bool,
        duration_ms: Optional[float] = None
    ) -> None:
        """记录第三方 API 调用
        
        验证需求：10.3 - 记录第三方 API 调用次数和响应时间
        
        Args:
            success: 是否成功
            duration_ms: 调用耗时（毫秒）
        """
        with self._lock:
            self._metrics.third_party_calls += 1
            
            if success:
                self._metrics.third_party_successes += 1
            else:
                self._metrics.third_party_failures += 1
            
            if duration_ms is not None:
                self._metrics.third_party_total_duration_ms += duration_ms
    
    def record_decision(self, decision: str) -> None:
        """记录决策结果
        
        Args:
            decision: 决策结果 (pass | warn | rewrite | reject)
        """
        with self._lock:
            if decision == "pass":
                self._metrics.decisions_pass += 1
            elif decision == "warn":
                self._metrics.decisions_warn += 1
            elif decision == "rewrite":
                self._metrics.decisions_rewrite += 1
            elif decision == "reject":
                self._metrics.decisions_reject += 1
    
    def get_snapshot(self) -> MetricSnapshot:
        """获取当前指标快照
        
        Returns:
            当前指标快照的副本
        """
        with self._lock:
            # 创建一个新的快照对象，避免外部修改
            return MetricSnapshot(
                timestamp=datetime.now(timezone.utc),
                total_requests=self._metrics.total_requests,
                vector_retrieval_attempts=self._metrics.vector_retrieval_attempts,
                vector_retrieval_hits=self._metrics.vector_retrieval_hits,
                vector_retrieval_total_similarity=self._metrics.vector_retrieval_total_similarity,
                vector_retrieval_total_duration_ms=self._metrics.vector_retrieval_total_duration_ms,
                cache_attempts=self._metrics.cache_attempts,
                cache_hits=self._metrics.cache_hits,
                third_party_calls=self._metrics.third_party_calls,
                third_party_successes=self._metrics.third_party_successes,
                third_party_failures=self._metrics.third_party_failures,
                third_party_total_duration_ms=self._metrics.third_party_total_duration_ms,
                decisions_pass=self._metrics.decisions_pass,
                decisions_warn=self._metrics.decisions_warn,
                decisions_rewrite=self._metrics.decisions_rewrite,
                decisions_reject=self._metrics.decisions_reject,
                total_duration_ms=self._metrics.total_duration_ms,
            )
    
    def reset(self) -> None:
        """重置所有指标"""
        with self._lock:
            self._metrics = MetricSnapshot(timestamp=datetime.now(timezone.utc))
            self._start_time = datetime.now(timezone.utc)
    
    def get_summary(self) -> Dict[str, Any]:
        """获取指标摘要
        
        Returns:
            包含所有指标的字典
        """
        snapshot = self.get_snapshot()
        summary = snapshot.to_dict()
        
        # 添加运行时间
        with self._lock:
            uptime_seconds = (datetime.now(timezone.utc) - self._start_time).total_seconds()
        
        summary["uptime_seconds"] = round(uptime_seconds, 2)
        summary["requests_per_second"] = (
            round(snapshot.total_requests / uptime_seconds, 2)
            if uptime_seconds > 0
            else 0.0
        )
        
        return summary


# 全局指标收集器实例
global_metrics = MetricsCollector()
