"""单元测试 - CacheLayer"""

import pytest
import hashlib
from unittest.mock import AsyncMock, MagicMock, patch
from moderation_service.infrastructure.cache import CacheLayer


class TestCacheLayer:
    """CacheLayer 单元测试"""
    
    def test_make_key_consistency(self):
        """测试相同输入生成相同的缓存键
        
        验证需求：7.3
        """
        cache = CacheLayer()
        
        model = "gpt-4"
        text = "Hello World"
        
        # 多次调用应该生成相同的键
        key1 = cache.make_key(model, text)
        key2 = cache.make_key(model, text)
        
        assert key1 == key2
        assert isinstance(key1, str)
        assert len(key1) == 64  # SHA256 哈希长度
    
    def test_make_key_normalization(self):
        """测试文本标准化
        
        验证需求：7.3
        """
        cache = CacheLayer()
        
        model = "gpt-4"
        
        # 不同的空格和大小写应该生成相同的键
        key1 = cache.make_key(model, "Hello World")
        key2 = cache.make_key(model, "  hello world  ")
        key3 = cache.make_key(model, "HELLO WORLD")
        
        assert key1 == key2 == key3
    
    def test_make_key_different_texts(self):
        """测试不同文本生成不同的键
        
        验证需求：7.3
        """
        cache = CacheLayer()
        
        model = "gpt-4"
        
        key1 = cache.make_key(model, "Hello")
        key2 = cache.make_key(model, "World")
        
        assert key1 != key2
    
    def test_make_key_different_models(self):
        """测试不同模型生成不同的键
        
        验证需求：7.3
        """
        cache = CacheLayer()
        
        text = "Hello World"
        
        key1 = cache.make_key("gpt-4", text)
        key2 = cache.make_key("gpt-3.5", text)
        
        assert key1 != key2
    
    def test_make_key_special_characters(self):
        """测试特殊字符处理"""
        cache = CacheLayer()
        
        model = "gpt-4"
        text = "你好世界！@#$%^&*()"
        
        # 应该能够处理特殊字符
        key = cache.make_key(model, text)
        assert isinstance(key, str)
        assert len(key) == 64
    
    def test_make_key_empty_text(self):
        """测试空文本处理"""
        cache = CacheLayer()
        
        model = "gpt-4"
        
        # 空文本和只有空格的文本应该生成相同的键
        key1 = cache.make_key(model, "")
        key2 = cache.make_key(model, "   ")
        
        assert key1 == key2
    
    def test_make_key_format(self):
        """测试键的格式"""
        cache = CacheLayer()
        
        model = "gpt-4"
        text = "test"
        
        # 验证生成的键是正确的 SHA256 格式
        key = cache.make_key(model, text)
        
        # 手动计算期望的哈希值
        normalized = text.strip().lower()
        raw = f"{model}:{normalized}"
        expected = hashlib.sha256(raw.encode('utf-8')).hexdigest()
        
        assert key == expected
    
    @pytest.mark.asyncio
    async def test_get_nonexistent_key(self):
        """测试获取不存在的键
        
        验证需求：7.2
        """
        # Mock Redis client
        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(return_value=None)
        
        with patch('redis.asyncio.from_url', return_value=mock_redis):
            cache = CacheLayer()
            result = await cache.get("nonexistent_key")
            
            assert result is None
            mock_redis.get.assert_called_once_with("nonexistent_key")
            
            await cache.close()
    
    @pytest.mark.asyncio
    async def test_set_and_get(self):
        """测试设置和获取缓存
        
        验证需求：7.2, 7.5, 7.6
        """
        import json
        
        # Mock Redis client
        storage = {}
        
        async def mock_get(key):
            return storage.get(key)
        
        async def mock_setex(key, ttl, value):
            storage[key] = value
        
        mock_redis = AsyncMock()
        mock_redis.get = mock_get
        mock_redis.setex = mock_setex
        
        with patch('redis.asyncio.from_url', return_value=mock_redis):
            cache = CacheLayer()
            
            key = "test_key"
            value = {
                "score": 0.8,
                "label": "pass",
                "timestamp": "2025-01-20"
            }
            
            # 设置缓存
            await cache.set(key, value, ttl=60)
            
            # 获取缓存
            result = await cache.get(key)
            
            assert result is not None
            assert result == value
            assert result["score"] == 0.8
            assert result["label"] == "pass"
            
            await cache.close()
    
    @pytest.mark.asyncio
    async def test_set_with_chinese_characters(self):
        """测试中文字符的缓存"""
        import json
        
        # Mock Redis client
        storage = {}
        
        async def mock_get(key):
            return storage.get(key)
        
        async def mock_setex(key, ttl, value):
            storage[key] = value
        
        mock_redis = AsyncMock()
        mock_redis.get = mock_get
        mock_redis.setex = mock_setex
        
        with patch('redis.asyncio.from_url', return_value=mock_redis):
            cache = CacheLayer()
            
            key = "test_chinese"
            value = {
                "text": "你好世界",
                "score": 0.9
            }
            
            await cache.set(key, value)
            result = await cache.get(key)
            
            assert result is not None
            assert result["text"] == "你好世界"
            
            await cache.close()
    
    @pytest.mark.asyncio
    async def test_set_overwrites_existing(self):
        """测试覆盖已存在的缓存"""
        import json
        
        # Mock Redis client
        storage = {}
        
        async def mock_get(key):
            return storage.get(key)
        
        async def mock_setex(key, ttl, value):
            storage[key] = value
        
        mock_redis = AsyncMock()
        mock_redis.get = mock_get
        mock_redis.setex = mock_setex
        
        with patch('redis.asyncio.from_url', return_value=mock_redis):
            cache = CacheLayer()
            
            key = "test_overwrite"
            
            # 第一次设置
            value1 = {"score": 0.5}
            await cache.set(key, value1)
            
            # 第二次设置（覆盖）
            value2 = {"score": 0.9}
            await cache.set(key, value2)
            
            # 应该返回最新的值
            result = await cache.get(key)
            assert result is not None
            assert result["score"] == 0.9
            
            await cache.close()
    
    @pytest.mark.asyncio
    async def test_default_ttl(self):
        """测试默认 TTL 值"""
        import json
        
        # Mock Redis client
        storage = {}
        ttl_storage = {}
        
        async def mock_get(key):
            return storage.get(key)
        
        async def mock_setex(key, ttl, value):
            storage[key] = value
            ttl_storage[key] = ttl
        
        mock_redis = AsyncMock()
        mock_redis.get = mock_get
        mock_redis.setex = mock_setex
        
        with patch('redis.asyncio.from_url', return_value=mock_redis):
            cache = CacheLayer()
            
            key = "test_ttl"
            value = {"data": "test"}
            
            # 使用默认 TTL（7天）
            await cache.set(key, value)
            
            # 应该能够立即获取
            result = await cache.get(key)
            assert result is not None
            
            # 验证 TTL 是默认值（7天 = 604800秒）
            assert ttl_storage[key] == 604800
            
            await cache.close()
    
    @pytest.mark.asyncio
    async def test_custom_ttl(self):
        """测试自定义 TTL 值"""
        import json
        
        # Mock Redis client
        storage = {}
        ttl_storage = {}
        
        async def mock_get(key):
            return storage.get(key)
        
        async def mock_setex(key, ttl, value):
            storage[key] = value
            ttl_storage[key] = ttl
        
        mock_redis = AsyncMock()
        mock_redis.get = mock_get
        mock_redis.setex = mock_setex
        
        with patch('redis.asyncio.from_url', return_value=mock_redis):
            cache = CacheLayer()
            
            key = "test_custom_ttl"
            value = {"data": "test"}
            
            # 使用自定义 TTL
            await cache.set(key, value, ttl=1)
            
            # 应该能够立即获取
            result = await cache.get(key)
            assert result is not None
            
            # 验证 TTL 是自定义值
            assert ttl_storage[key] == 1
            
            await cache.close()
    
    @pytest.mark.asyncio
    async def test_get_handles_redis_error(self):
        """测试 get 方法处理 Redis 错误"""
        # Mock Redis client that raises an error
        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(side_effect=Exception("Redis connection error"))
        
        with patch('redis.asyncio.from_url', return_value=mock_redis):
            cache = CacheLayer()
            
            # 应该返回 None 而不是抛出异常
            result = await cache.get("test_key")
            assert result is None
            
            await cache.close()
    
    @pytest.mark.asyncio
    async def test_set_handles_redis_error(self):
        """测试 set 方法处理 Redis 错误"""
        # Mock Redis client that raises an error
        mock_redis = AsyncMock()
        mock_redis.setex = AsyncMock(side_effect=Exception("Redis connection error"))
        
        with patch('redis.asyncio.from_url', return_value=mock_redis):
            cache = CacheLayer()
            
            # 应该静默失败而不是抛出异常
            await cache.set("test_key", {"data": "test"})
            
            await cache.close()

