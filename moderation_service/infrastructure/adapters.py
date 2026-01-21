"""第三方平台适配器接口"""

from abc import ABC, abstractmethod
from typing import Any


class ThirdPartyAPIError(Exception):
    """第三方 API 调用失败异常"""
    
    def __init__(
        self, 
        message: str, 
        provider: str | None = None, 
        status_code: int | None = None
    ):
        self.message = message
        self.provider = provider
        self.status_code = status_code
        super().__init__(self.message)


class ThirdPartyAdapter(ABC):
    """
    第三方平台适配器接口
    
    由服务端程序实现，用于调用第三方审核服务。
    """
    
    @abstractmethod
    async def get_intimacy_score(
        self, 
        text: str, 
        context: dict[str, Any]
    ) -> float:
        """
        调用第三方平台获取亲密度评分
        
        Args:
            text: 待审核文本
            context: 上下文信息，包含用户画像等
            
        Returns:
            0~1 之间的亲密度评分
            
        Raises:
            ThirdPartyAPIError: 当 API 调用失败时
        """
        pass
