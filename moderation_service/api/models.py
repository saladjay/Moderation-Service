"""API 请求和响应模型"""

from typing import Any

from pydantic import BaseModel, Field


class ModerationRequest(BaseModel):
    """
    审核请求模型

    实现需求：
    - 9.2: 接收包含 text、dimensions、context 和 policy 的请求体
    """

    text: str = Field(
        ...,
        description="待审核文本",
        min_length=1,
        examples=["你好，很高兴认识你"],
    )
    dimensions: list[str] | None = Field(
        default=None,
        description="审核维度列表，如 ['intimacy', 'safety']。如果为 None，使用服务默认配置",
        examples=[["intimacy"]],
    )
    context: dict[str, Any] | None = Field(
        default=None,
        description="上下文信息，包含用户画像等",
        examples=[
            {
                "profile": {
                    "age": 25,
                    "gender": "female",
                    "persona": "温柔体贴",
                    "intimacy_stage": 1,
                },
                "profile_version": "v1.0",
            }
        ],
    )
    policy: str | None = Field(
        default=None,
        description="策略名称，如果为 None，使用服务默认策略",
        examples=["default"],
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "text": "你好，很高兴认识你",
                    "dimensions": ["intimacy"],
                    "context": {
                        "profile": {
                            "age": 25,
                            "gender": "female",
                            "persona": "温柔体贴",
                            "intimacy_stage": 1,
                        },
                        "profile_version": "v1.0",
                    },
                    "policy": "default",
                }
            ]
        }
    }


class PluginResult(BaseModel):
    """单个插件的审核结果"""

    score: float = Field(..., description="0~1 之间的评分", ge=0.0, le=1.0)
    label: str = Field(..., description="决策标签", pattern="^(pass|warn|rewrite|reject)$")
    reason: str = Field(..., description="决策原因")
    extra: dict[str, Any] = Field(default_factory=dict, description="额外信息")


class Decision(BaseModel):
    """最终决策"""

    final: str = Field(..., description="最终决策", pattern="^(pass|warn|rewrite|reject)$")
    by: str | None = Field(None, description="触发决策的插件名称")
    details: dict[str, Any] = Field(default_factory=dict, description="触发决策的插件详细结果")


class Metadata(BaseModel):
    """审核元数据"""

    dimensions: list[str] = Field(default_factory=list, description="实际使用的审核维度列表")
    policy: str = Field(..., description="使用的策略名称")
    duration_ms: float = Field(..., description="审核耗时（毫秒）", ge=0.0)


class ModerationResponse(BaseModel):
    """
    审核响应模型

    实现需求：
    - 9.3: 返回包含 decision 和 results 的响应体
    - 9.6: 在响应中返回每个审核维度的详细结果
    - 9.7: 在响应中返回最终决策和触发决策的维度
    """

    decision: Decision = Field(..., description="最终决策")
    results: dict[str, PluginResult] = Field(..., description="各审核维度的详细结果")
    metadata: Metadata = Field(..., description="审核元数据")

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "decision": {
                        "final": "pass",
                        "by": None,
                        "details": {},
                    },
                    "results": {
                        "intimacy": {
                            "score": 0.3,
                            "label": "pass",
                            "reason": "intimacy_score=0.30",
                            "extra": {
                                "rule": 0.2,
                                "local": None,
                                "third": 0.4,
                                "source": "computed",
                            },
                        }
                    },
                    "metadata": {
                        "dimensions": ["intimacy"],
                        "policy": "default",
                        "duration_ms": 125.5,
                    },
                }
            ]
        }
    }


class ErrorResponse(BaseModel):
    """错误响应模型"""

    error: str = Field(..., description="错误类型")
    message: str = Field(..., description="错误消息")
    details: dict[str, Any] | None = Field(None, description="错误详情")
