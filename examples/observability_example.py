"""可观测性功能示例

演示如何使用结构化日志和指标收集功能。
"""

import asyncio
import json

from moderation_service.utils.logger import get_structured_logger
from moderation_service.utils.metrics import global_metrics
from moderation_service.core.service import ModerationService


async def main():
    """演示可观测性功能"""
    
    # 1. 使用结构化日志
    print("=" * 60)
    print("1. 结构化日志示例")
    print("=" * 60)
    
    logger = get_structured_logger("observability_example")
    
    # 记录基本日志
    logger.info("Application started", version="1.0.0", environment="development")
    
    # 记录审核请求
    logger.log_request(
        text="你好，很高兴认识你",
        dimensions=["intimacy"],
        context={"profile": {"age": 25}, "profile_version": "v1.0"},
        policy="default",
    )
    
    # 记录向量检索
    logger.log_vector_retrieval(
        dimension="intimacy",
        hit=True,
        similarity=0.95,
        duration_ms=50.0,
    )
    
    # 记录缓存访问
    logger.log_cache_access(
        dimension="intimacy",
        hit=True,
        key="abc123def456",
    )
    
    # 记录第三方调用
    logger.log_third_party_call(
        dimension="intimacy",
        provider="openai",
        success=True,
        duration_ms=200.0,
    )
    
    # 记录性能指标
    logger.log_performance(
        operation="moderation_check",
        duration_ms=123.45,
        text_length=100,
        dimensions_count=1,
    )
    
    print("\n")
    
    # 2. 使用指标收集
    print("=" * 60)
    print("2. 指标收集示例")
    print("=" * 60)
    
    # 重置指标以获得干净的状态
    global_metrics.reset()
    
    # 模拟一些审核请求
    print("\n模拟 10 次审核请求...")
    for i in range(10):
        # 记录请求
        global_metrics.record_request(duration_ms=100.0 + i * 10)
        
        # 模拟向量检索（70% 命中率）
        hit = i < 7
        global_metrics.record_vector_retrieval(
            hit=hit,
            similarity=0.95 if hit else None,
            duration_ms=50.0,
        )
        
        # 模拟缓存访问（80% 命中率）
        cache_hit = i < 8
        global_metrics.record_cache_access(hit=cache_hit)
        
        # 模拟第三方调用（只在缓存未命中时）
        if not cache_hit:
            success = i % 2 == 0  # 50% 成功率
            global_metrics.record_third_party_call(
                success=success,
                duration_ms=200.0,
            )
        
        # 记录决策
        if i < 7:
            decision = "pass"
        elif i < 9:
            decision = "warn"
        else:
            decision = "reject"
        global_metrics.record_decision(decision)
    
    # 获取指标摘要
    print("\n指标摘要:")
    summary = global_metrics.get_summary()
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    
    print("\n")
    
    # 3. 集成到 ModerationService
    print("=" * 60)
    print("3. 集成到 ModerationService 示例")
    print("=" * 60)
    
    # 创建服务实例
    service = ModerationService(
        default_dimensions=["intimacy"],
        default_policy="default",
    )
    
    # 重置指标
    global_metrics.reset()
    
    # 执行审核（会自动记录指标）
    print("\n执行审核请求...")
    try:
        result = await service.check(
            text="你好，很高兴认识你",
            context={
                "profile": {
                    "age": 25,
                    "gender": "female",
                    "persona": "温柔体贴",
                    "intimacy_stage": 1,
                },
                "profile_version": "v1.0",
            },
        )
        
        print(f"\n审核结果: {result['decision']['final']}")
        print(f"处理耗时: {result['metadata']['duration_ms']} ms")
    except Exception as e:
        print(f"审核失败: {e}")
    
    # 查看更新后的指标
    print("\n更新后的指标:")
    summary = global_metrics.get_summary()
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    
    print("\n")
    
    # 4. 指标分析
    print("=" * 60)
    print("4. 指标分析")
    print("=" * 60)
    
    snapshot = global_metrics.get_snapshot()
    
    print(f"\n总请求数: {snapshot.total_requests}")
    print(f"平均处理时间: {snapshot.avg_request_duration_ms:.2f} ms")
    
    if snapshot.vector_retrieval_attempts > 0:
        print(f"\n向量检索:")
        print(f"  - 尝试次数: {snapshot.vector_retrieval_attempts}")
        print(f"  - 命中次数: {snapshot.vector_retrieval_hits}")
        print(f"  - 命中率: {snapshot.vector_hit_rate:.2%}")
        print(f"  - 平均相似度: {snapshot.avg_vector_similarity:.3f}")
        print(f"  - 平均耗时: {snapshot.avg_vector_duration_ms:.2f} ms")
    
    if snapshot.cache_attempts > 0:
        print(f"\n缓存:")
        print(f"  - 尝试次数: {snapshot.cache_attempts}")
        print(f"  - 命中次数: {snapshot.cache_hits}")
        print(f"  - 命中率: {snapshot.cache_hit_rate:.2%}")
    
    if snapshot.third_party_calls > 0:
        print(f"\n第三方 API:")
        print(f"  - 调用次数: {snapshot.third_party_calls}")
        print(f"  - 成功次数: {snapshot.third_party_successes}")
        print(f"  - 失败次数: {snapshot.third_party_failures}")
        print(f"  - 成功率: {snapshot.third_party_success_rate:.2%}")
        print(f"  - 平均耗时: {snapshot.avg_third_party_duration_ms:.2f} ms")
    
    print(f"\n决策分布:")
    print(f"  - Pass: {snapshot.decisions_pass}")
    print(f"  - Warn: {snapshot.decisions_warn}")
    print(f"  - Rewrite: {snapshot.decisions_rewrite}")
    print(f"  - Reject: {snapshot.decisions_reject}")
    
    print("\n" + "=" * 60)
    print("示例完成！")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
