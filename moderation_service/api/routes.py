"""FastAPI 路由定义"""

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import JSONResponse

from moderation_service.api.models import (
    ErrorResponse,
    ModerationRequest,
    ModerationResponse,
)
from moderation_service.core.service import ModerationService
from moderation_service.utils.metrics import global_metrics

logger = logging.getLogger(__name__)

# 创建路由器
router = APIRouter(prefix="/moderation", tags=["moderation"])


def get_moderation_service(request: Request) -> ModerationService:
    """
    从请求中获取 ModerationService 实例

    ModerationService 应该在应用启动时创建并存储在 app.state 中
    """
    if not hasattr(request.app.state, "moderation_service"):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="ModerationService not initialized",
        )
    return request.app.state.moderation_service


@router.post(
    "/check",
    response_model=ModerationResponse,
    status_code=status.HTTP_200_OK,
    summary="执行内容审核",
    description="""
    对文本内容进行多维度审核。

    支持的审核维度：
    - intimacy: 亲密度审核
    - safety: 安全内容审核（未来）
    - anthro: 拟人度审核（未来）

    实现需求：
    - 9.1: 提供 POST /moderation/check 端点用于通用审核
    - 9.2: 接收包含 text、dimensions、context 和 policy 的请求体
    - 9.3: 返回包含 decision 和 results 的响应体
    - 9.4: 支持通过 dimensions 参数指定启用的审核维度列表
    - 9.5: 支持通过 policy 参数指定使用的策略名称
    - 9.6: 在响应中返回每个审核维度的详细结果
    - 9.7: 在响应中返回最终决策和触发决策的维度
    """,
    responses={
        200: {
            "description": "审核成功",
            "model": ModerationResponse,
        },
        400: {
            "description": "请求参数错误",
            "model": ErrorResponse,
        },
        500: {
            "description": "服务器内部错误",
            "model": ErrorResponse,
        },
    },
)
async def check_moderation(
    request: Request,
    moderation_request: ModerationRequest,
) -> ModerationResponse:
    """
    执行内容审核

    Args:
        request: FastAPI 请求对象
        moderation_request: 审核请求

    Returns:
        审核结果

    Raises:
        HTTPException: 当审核失败时

    Examples:
        ```bash
        curl -X POST "http://localhost:8000/moderation/check" \\
             -H "Content-Type: application/json" \\
             -d '{
                   "text": "你好，很高兴认识你",
                   "dimensions": ["intimacy"],
                   "context": {
                     "profile": {
                       "age": 25,
                       "gender": "female",
                       "persona": "温柔体贴",
                       "intimacy_stage": 1
                     },
                     "profile_version": "v1.0"
                   },
                   "policy": "default"
                 }'
        ```
    """
    try:
        # 获取服务实例
        service = get_moderation_service(request)

        # 执行审核
        result = await service.check(
            text=moderation_request.text,
            dimensions=moderation_request.dimensions,
            context=moderation_request.context,
            policy=moderation_request.policy,
        )

        # 转换为响应模型
        return ModerationResponse(**result)

    except ValueError as e:
        # 参数错误（如未知的维度）
        logger.warning(f"Invalid request: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except Exception as e:
        # 其他错误
        logger.error(f"Moderation check failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error",
        )


@router.get(
    "/health",
    status_code=status.HTTP_200_OK,
    summary="健康检查",
    description="检查服务是否正常运行",
)
async def health_check() -> dict[str, str]:
    """
    健康检查端点

    Returns:
        服务状态
    """
    return {"status": "healthy"}


@router.get(
    "/metrics",
    status_code=status.HTTP_200_OK,
    summary="获取服务指标",
    description="""
    获取审核服务的性能和业务指标。
    
    包含的指标：
    - 总请求数和平均处理时间
    - 向量检索命中率和平均相似度
    - 缓存命中率
    - 第三方 API 调用统计
    - 决策分布统计
    
    验证需求：10.2, 10.3, 10.4
    """,
)
async def get_metrics() -> dict[str, Any]:
    """
    获取服务指标
    
    Returns:
        包含所有指标的字典
    """
    return global_metrics.get_summary()


@router.post(
    "/metrics/reset",
    status_code=status.HTTP_200_OK,
    summary="重置指标",
    description="重置所有收集的指标（用于测试或定期清理）",
)
async def reset_metrics() -> dict[str, str]:
    """
    重置所有指标
    
    Returns:
        操作结果
    """
    global_metrics.reset()
    return {"status": "metrics reset successfully"}


# 全局异常处理器
async def moderation_exception_handler(
    request: Request, exc: Exception
) -> JSONResponse:
    """
    全局异常处理器

    捕获所有未处理的异常并返回统一的错误响应
    """
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": "InternalServerError",
            "message": "An unexpected error occurred",
            "details": None,
        },
    )
