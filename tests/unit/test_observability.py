"""测试可观测性功能 - 日志和指标"""

import pytest
import json
from datetime import datetime, timezone

from moderation_service.utils.logger import (
    StructuredFormatter,
    StructuredLogger,
    get_structured_logger,
)
from moderation_service.utils.metrics import (
    MetricsCollector,
    MetricSnapshot,
    global_metrics,
)


class TestStructuredLogging:
    """测试结构化日志功能"""
    
    def test_structured_formatter_basic(self):
        """测试结构化格式化器基本功能"""
        import logging
        
        formatter = StructuredFormatter()
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=10,
            msg="Test message",
            args=(),
            exc_info=None,
        )
        
        result = formatter.format(record)
        log_data = json.loads(result)
        
        assert log_data["level"] == "INFO"
        assert log_data["message"] == "Test message"
        assert log_data["logger"] == "test"
        assert "timestamp" in log_data
    
    def test_structured_formatter_with_extra_fields(self):
        """测试结构化格式化器附加字段"""
        import logging
        
        formatter = StructuredFormatter()
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=10,
            msg="Test message",
            args=(),
            exc_info=None,
        )
        record.extra_fields = {"user_id": 123, "request_id": "abc"}
        
        result = formatter.format(record)
        log_data = json.loads(result)
        
        assert log_data["user_id"] == 123
        assert log_data["request_id"] == "abc"
    
    def test_structured_logger_basic(self):
        """测试结构化日志记录器基本功能"""
        import logging
        
        logger = logging.getLogger("test_structured")
        structured = StructuredLogger(logger)
        
        # 测试不同级别的日志
        structured.debug("Debug message", key="value")
        structured.info("Info message", count=42)
        structured.warning("Warning message")
        structured.error("Error message")
    
    def test_structured_logger_request_logging(self):
        """测试请求日志记录"""
        structured = get_structured_logger("test_request")
        
        structured.log_request(
            text="测试文本",
            dimensions=["intimacy"],
            context={"profile": {"age": 25}, "profile_version": "v1.0"},
            policy="default",
        )
    
    def test_structured_logger_response_logging(self):
        """测试响应日志记录"""
        structured = get_structured_logger("test_response")
        
        structured.log_response(
            decision={"final": "pass", "by": None},
            results={"intimacy": {"score": 0.3, "label": "pass"}},
            duration_ms=123.45,
        )
    
    def test_structured_logger_vector_retrieval(self):
        """测试向量检索日志记录"""
        structured = get_structured_logger("test_vector")
        
        structured.log_vector_retrieval(
            dimension="intimacy",
            hit=True,
            similarity=0.95,
            duration_ms=50.0,
        )
    
    def test_structured_logger_cache_access(self):
        """测试缓存访问日志记录"""
        structured = get_structured_logger("test_cache")
        
        structured.log_cache_access(
            dimension="intimacy",
            hit=True,
            key="abc123def456",
        )
    
    def test_structured_logger_third_party_call(self):
        """测试第三方调用日志记录"""
        structured = get_structured_logger("test_third_party")
        
        structured.log_third_party_call(
            dimension="intimacy",
            provider="openai",
            success=True,
            duration_ms=200.0,
        )


class TestMetricsCollector:
    """测试指标收集器"""
    
    def test_metrics_collector_initialization(self):
        """测试指标收集器初始化"""
        collector = MetricsCollector()
        snapshot = collector.get_snapshot()
        
        assert snapshot.total_requests == 0
        assert snapshot.vector_retrieval_attempts == 0
        assert snapshot.cache_attempts == 0
        assert snapshot.third_party_calls == 0
    
    def test_record_request(self):
        """测试记录请求"""
        collector = MetricsCollector()
        
        collector.record_request(100.0)
        collector.record_request(200.0)
        
        snapshot = collector.get_snapshot()
        assert snapshot.total_requests == 2
        assert snapshot.total_duration_ms == 300.0
        assert snapshot.avg_request_duration_ms == 150.0
    
    def test_record_vector_retrieval(self):
        """测试记录向量检索"""
        collector = MetricsCollector()
        
        # 记录命中
        collector.record_vector_retrieval(hit=True, similarity=0.95, duration_ms=50.0)
        collector.record_vector_retrieval(hit=True, similarity=0.90, duration_ms=60.0)
        
        # 记录未命中
        collector.record_vector_retrieval(hit=False, duration_ms=40.0)
        
        snapshot = collector.get_snapshot()
        assert snapshot.vector_retrieval_attempts == 3
        assert snapshot.vector_retrieval_hits == 2
        assert snapshot.vector_hit_rate == pytest.approx(2/3)
        assert snapshot.avg_vector_similarity == pytest.approx(0.925)
        assert snapshot.avg_vector_duration_ms == pytest.approx(50.0)
    
    def test_record_cache_access(self):
        """测试记录缓存访问"""
        collector = MetricsCollector()
        
        collector.record_cache_access(hit=True)
        collector.record_cache_access(hit=True)
        collector.record_cache_access(hit=False)
        
        snapshot = collector.get_snapshot()
        assert snapshot.cache_attempts == 3
        assert snapshot.cache_hits == 2
        assert snapshot.cache_hit_rate == pytest.approx(2/3)
    
    def test_record_third_party_call(self):
        """测试记录第三方调用"""
        collector = MetricsCollector()
        
        collector.record_third_party_call(success=True, duration_ms=100.0)
        collector.record_third_party_call(success=True, duration_ms=200.0)
        collector.record_third_party_call(success=False, duration_ms=50.0)
        
        snapshot = collector.get_snapshot()
        assert snapshot.third_party_calls == 3
        assert snapshot.third_party_successes == 2
        assert snapshot.third_party_failures == 1
        assert snapshot.third_party_success_rate == pytest.approx(2/3)
        assert snapshot.avg_third_party_duration_ms == pytest.approx(116.67, rel=0.01)
    
    def test_record_decision(self):
        """测试记录决策"""
        collector = MetricsCollector()
        
        collector.record_decision("pass")
        collector.record_decision("pass")
        collector.record_decision("warn")
        collector.record_decision("rewrite")
        collector.record_decision("reject")
        
        snapshot = collector.get_snapshot()
        assert snapshot.decisions_pass == 2
        assert snapshot.decisions_warn == 1
        assert snapshot.decisions_rewrite == 1
        assert snapshot.decisions_reject == 1
    
    def test_get_summary(self):
        """测试获取指标摘要"""
        collector = MetricsCollector()
        
        # 记录一些数据
        collector.record_request(100.0)
        collector.record_vector_retrieval(hit=True, similarity=0.95)
        collector.record_cache_access(hit=True)
        collector.record_third_party_call(success=True, duration_ms=200.0)
        collector.record_decision("pass")
        
        summary = collector.get_summary()
        
        assert "timestamp" in summary
        assert "total_requests" in summary
        assert "vector_retrieval" in summary
        assert "cache" in summary
        assert "third_party" in summary
        assert "decisions" in summary
        assert "performance" in summary
        assert "uptime_seconds" in summary
        assert "requests_per_second" in summary
    
    def test_reset_metrics(self):
        """测试重置指标"""
        collector = MetricsCollector()
        
        # 记录一些数据
        collector.record_request(100.0)
        collector.record_vector_retrieval(hit=True, similarity=0.95)
        
        # 重置
        collector.reset()
        
        snapshot = collector.get_snapshot()
        assert snapshot.total_requests == 0
        assert snapshot.vector_retrieval_attempts == 0
    
    def test_metric_snapshot_to_dict(self):
        """测试指标快照转换为字典"""
        snapshot = MetricSnapshot(
            timestamp=datetime.now(timezone.utc),
            total_requests=10,
            vector_retrieval_attempts=5,
            vector_retrieval_hits=3,
            vector_retrieval_total_similarity=2.85,
            cache_attempts=8,
            cache_hits=6,
            third_party_calls=2,
            third_party_successes=2,
            third_party_failures=0,
        )
        
        data = snapshot.to_dict()
        
        assert data["total_requests"] == 10
        assert data["vector_retrieval"]["attempts"] == 5
        assert data["vector_retrieval"]["hits"] == 3
        assert data["vector_retrieval"]["hit_rate"] == 0.6
        assert data["cache"]["hit_rate"] == 0.75
        assert data["third_party"]["success_rate"] == 1.0
    
    def test_thread_safety(self):
        """测试线程安全性"""
        import threading
        
        collector = MetricsCollector()
        
        def record_data():
            for _ in range(100):
                collector.record_request(10.0)
                collector.record_vector_retrieval(hit=True, similarity=0.9)
                collector.record_cache_access(hit=True)
        
        # 创建多个线程
        threads = [threading.Thread(target=record_data) for _ in range(10)]
        
        # 启动所有线程
        for t in threads:
            t.start()
        
        # 等待所有线程完成
        for t in threads:
            t.join()
        
        # 验证结果
        snapshot = collector.get_snapshot()
        assert snapshot.total_requests == 1000
        assert snapshot.vector_retrieval_attempts == 1000
        assert snapshot.cache_attempts == 1000


class TestGlobalMetrics:
    """测试全局指标实例"""
    
    def test_global_metrics_exists(self):
        """测试全局指标实例存在"""
        assert global_metrics is not None
        assert isinstance(global_metrics, MetricsCollector)
    
    def test_global_metrics_can_record(self):
        """测试全局指标可以记录数据"""
        # 重置以确保干净状态
        global_metrics.reset()
        
        # 记录数据
        global_metrics.record_request(100.0)
        
        snapshot = global_metrics.get_snapshot()
        assert snapshot.total_requests >= 1  # 可能有其他测试也在使用
