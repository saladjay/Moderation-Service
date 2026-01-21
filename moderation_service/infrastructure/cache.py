"""缓存层实现 - Redis 缓存"""

import hashlib
import json
import logging
from typing import Dict, Any, Optional
import redis.asyncio as redis

logger = logging.getLogger(__name__)


class CacheLayer:
    """Redis 缓存层
    
    用于缓存第三方 API 调用结果，降低重复调用成本。
    
    验证需求：7.2, 7.3, 7.6
    """
    
    def __init__(self, redis_url: str = "redis://localhost:6379/0"):
        """初始化缓存层
        
        Args:
            redis_url: Redis 连接 URL
        """
        self.redis_url = redis_url
        self._client: Optional[redis.Redis] = None
    
    async def _get_client(self) -> redis.Redis:
        """获取或创建 Redis 客户端"""
        if self._client is None:
            self._client = redis.from_url(self.redis_url, decode_responses=True)
        return self._client
    
    def make_key(self, model: str, text: str) -> str:
        """生成缓存 key
        
        使用模型名称和文本内容生成唯一的缓存键。
        文本会被标准化（去除首尾空格并转小写）以提高缓存命中率。
        
        Args:
            model: 模型名称/版本
            text: 文本内容
            
        Returns:
            SHA256 哈希值作为缓存键
            
        验证需求：7.3
        """
        # 标准化文本：去除首尾空格并转小写
        normalized_text = text.strip().lower()
        
        # 组合模型和文本
        raw_key = f"{model}:{normalized_text}"
        
        # 生成 SHA256 哈希
        return hashlib.sha256(raw_key.encode('utf-8')).hexdigest()
    
    async def get(self, key: str) -> Optional[Dict[str, Any]]:
        """获取缓存
        
        降级策略：
        - Redis 连接失败：返回 None，不中断流程
        - 反序列化失败：返回 None，不中断流程
        
        Args:
            key: 缓存键
            
        Returns:
            缓存的字典数据，如果不存在或失败则返回 None
            
        验证需求：7.2, 7.4
        """
        try:
            client = await self._get_client()
            value = await client.get(key)
            
            if value:
                return json.loads(value)
            return None
        except json.JSONDecodeError as e:
            # JSON 解析失败，记录警告
            logger.warning(
                f"Cache value deserialization failed: {e}",
                extra={"degradation_mode": "cache_unavailable"}
            )
            return None
        except Exception as e:
            # 缓存失败不应影响核心功能，返回 None 表示缓存未命中
            logger.warning(
                f"Cache get failed (degraded): {e}",
                extra={"degradation_mode": "cache_unavailable"}
            )
            return None
    
    async def set(
        self, 
        key: str, 
        value: Dict[str, Any], 
        ttl: int = 604800  # 7 天
    ) -> None:
        """设置缓存
        
        降级策略：
        - Redis 连接失败：静默失败，不中断流程
        - 序列化失败：静默失败，不中断流程
        
        Args:
            key: 缓存键
            value: 要缓存的字典数据
            ttl: 过期时间（秒），默认 7 天
            
        验证需求：7.5, 7.6
        """
        try:
            client = await self._get_client()
            serialized = json.dumps(value, ensure_ascii=False)
            await client.setex(key, ttl, serialized)
        except (json.JSONDecodeError, TypeError) as e:
            # JSON 序列化失败，记录警告
            logger.warning(
                f"Cache value serialization failed: {e}",
                extra={"degradation_mode": "cache_unavailable"}
            )
        except Exception as e:
            # 缓存写入失败不应影响核心功能，静默失败
            logger.warning(
                f"Cache set failed (degraded): {e}",
                extra={"degradation_mode": "cache_unavailable"}
            )
    
    async def close(self) -> None:
        """关闭 Redis 连接"""
        if self._client:
            await self._client.aclose()
            self._client = None
