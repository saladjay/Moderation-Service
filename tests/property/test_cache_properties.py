"""缓存层属性测试

Feature: moderation-service
- Property 10: 缓存键一致性
- Property 11: 缓存优先级
- Property 12: 缓存写入完整性

验证需求：7.2, 7.3, 7.4, 7.5, 7.6
"""

import pytest
from hypothesis import given, strategies as st, settings
from unittest.mock import AsyncMock, patch
import json

from moderation_service.infrastructure.cache import CacheLayer


class TestCacheProperties:
    """缓存层属性测试类"""
    
    @pytest.mark.property
    @given(
        model=st.text(min_size=1, max_size=50),
        text=st.text(min_size=0, max_size=1000),
    )
    @settings(max_examples=100)
    def test_property_10_cache_key_consistency(self, model, text):
        """
        属性 10：缓存键一致性
        
        对于任何相同的文本和模型版本组合，Cache_Layer 必须生成相同的缓存键，
        确保缓存能够被正确命中。
        
        验证需求：7.3
        """
        cache = CacheLayer()
        
        # 多次调用应该生成相同的键
        key1 = cache.make_key(model, text)
        key2 = cache.make_key(model, text)
        key3 = cache.make_key(model, text)
        
        assert key1 == key2 == key3, (
            f"相同输入应该生成相同的缓存键，但得到了不同的键: "
            f"key1={key1}, key2={key2}, key3={key3}"
        )
        
        # 验证键的格式（SHA256 哈希）
        assert isinstance(key1, str), "缓存键必须是字符串"
        assert len(key1) == 64, "缓存键必须是 64 字符的 SHA256 哈希"
        assert all(c in '0123456789abcdef' for c in key1), (
            "缓存键必须是十六进制字符串"
        )
    
    @pytest.mark.property
    @given(
        model=st.text(min_size=1, max_size=50),
        text=st.text(min_size=1, max_size=1000),
    )
    @settings(max_examples=100)
    def test_property_10_cache_key_normalization(self, model, text):
        """
        属性 10：缓存键一致性（文本标准化）
        
        对于任何文本，无论其前后空格如何，Cache_Layer 必须生成相同的缓存键。
        对于大小写，由于 Unicode 复杂性（如 'ß' -> 'SS'），我们验证实现的一致性：
        相同的标准化输入（strip + lower）应该生成相同的键。
        
        验证需求：7.3
        """
        cache = CacheLayer()
        
        # 原始文本
        key_original = cache.make_key(model, text)
        
        # 添加前后空格
        key_with_spaces = cache.make_key(model, f"  {text}  ")
        
        # 转换为小写（与实现一致）
        key_lower = cache.make_key(model, text.lower())
        
        # 组合：空格 + 小写
        key_combined = cache.make_key(model, f"  {text.lower()}  ")
        
        # 所有变体应该生成相同的键
        assert key_original == key_with_spaces, (
            "添加空格不应该改变缓存键"
        )
        assert key_original == key_lower, (
            "转换为小写不应该改变缓存键"
        )
        assert key_original == key_combined, (
            "空格和小写组合不应该改变缓存键"
        )
    
    @pytest.mark.property
    @given(
        model1=st.text(min_size=1, max_size=50),
        model2=st.text(min_size=1, max_size=50),
        text1=st.text(min_size=1, max_size=1000),
        text2=st.text(min_size=1, max_size=1000),
    )
    @settings(max_examples=100)
    def test_property_10_cache_key_uniqueness(self, model1, model2, text1, text2):
        """
        属性 10：缓存键一致性（唯一性）
        
        对于任何不同的文本或模型版本组合，Cache_Layer 必须生成不同的缓存键。
        
        验证需求：7.3
        """
        cache = CacheLayer()
        
        # 标准化后如果输入相同，则跳过测试
        normalized_text1 = text1.strip().lower()
        normalized_text2 = text2.strip().lower()
        
        if model1 == model2 and normalized_text1 == normalized_text2:
            # 相同输入应该生成相同键，这已经在其他测试中验证
            return
        
        key1 = cache.make_key(model1, text1)
        key2 = cache.make_key(model2, text2)
        
        # 不同输入应该生成不同的键
        assert key1 != key2, (
            f"不同输入应该生成不同的缓存键，但得到了相同的键: "
            f"model1={model1}, text1={text1}, model2={model2}, text2={text2}"
        )
    
    @pytest.mark.property
    @pytest.mark.asyncio
    @given(
        model=st.text(min_size=1, max_size=50),
        text=st.text(min_size=1, max_size=1000),
        cached_value=st.dictionaries(
            keys=st.text(min_size=1, max_size=20),
            values=st.one_of(
                st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False),
                st.text(min_size=1, max_size=100),
                st.integers(),
            ),
            min_size=1,
            max_size=10,
        ),
    )
    @settings(max_examples=100)
    async def test_property_11_cache_priority(self, model, text, cached_value):
        """
        属性 11：缓存优先级
        
        对于任何第三方 API 调用请求，系统必须先检查缓存，
        只有在缓存未命中时才实际调用第三方 API。
        
        验证需求：7.2, 7.4
        """
        # Mock Redis client with cache hit
        cache_key_used = None
        get_call_count = 0
        
        async def mock_get(key):
            nonlocal cache_key_used, get_call_count
            cache_key_used = key
            get_call_count += 1
            # 返回缓存的值
            return json.dumps(cached_value, ensure_ascii=False)
        
        mock_redis = AsyncMock()
        mock_redis.get = mock_get
        
        with patch('redis.asyncio.from_url', return_value=mock_redis):
            cache = CacheLayer()
            
            # 生成缓存键
            expected_key = cache.make_key(model, text)
            
            # 获取缓存（应该命中）
            result = await cache.get(expected_key)
            
            # 验证缓存被查询
            assert cache_key_used == expected_key, (
                "缓存查询使用的键与预期不符"
            )
            
            # 验证 get 被调用了一次
            assert get_call_count == 1, (
                f"缓存 get 应该被调用一次，但实际调用了 {get_call_count} 次"
            )
            
            # 验证返回了缓存的值
            assert result is not None, "缓存命中时应该返回值"
            assert result == cached_value, (
                f"缓存返回的值与存储的值不符: "
                f"expected={cached_value}, got={result}"
            )
            
            await cache.close()
    
    @pytest.mark.property
    @pytest.mark.asyncio
    @given(
        model=st.text(min_size=1, max_size=50),
        text=st.text(min_size=1, max_size=1000),
    )
    @settings(max_examples=100)
    async def test_property_11_cache_miss_returns_none(self, model, text):
        """
        属性 11：缓存优先级（缓存未命中）
        
        对于任何缓存未命中的请求，Cache_Layer 必须返回 None，
        表示需要调用实际的 API。
        
        验证需求：7.2, 7.4
        """
        # Mock Redis client with cache miss
        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(return_value=None)
        
        with patch('redis.asyncio.from_url', return_value=mock_redis):
            cache = CacheLayer()
            
            # 生成缓存键
            cache_key = cache.make_key(model, text)
            
            # 获取缓存（应该未命中）
            result = await cache.get(cache_key)
            
            # 验证返回 None
            assert result is None, (
                "缓存未命中时应该返回 None"
            )
            
            # 验证 Redis get 被调用
            mock_redis.get.assert_called_once_with(cache_key)
            
            await cache.close()
    
    @pytest.mark.property
    @pytest.mark.asyncio
    @given(
        model=st.text(min_size=1, max_size=50),
        text=st.text(min_size=1, max_size=1000),
        api_result=st.dictionaries(
            keys=st.text(min_size=1, max_size=20),
            values=st.one_of(
                st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False),
                st.text(min_size=1, max_size=100),
                st.integers(),
            ),
            min_size=1,
            max_size=10,
        ),
        ttl=st.integers(min_value=1, max_value=86400),
    )
    @settings(max_examples=100)
    async def test_property_12_cache_write_completeness(
        self, model, text, api_result, ttl
    ):
        """
        属性 12：缓存写入完整性
        
        对于任何第三方 API 调用成功返回的结果，系统必须将结果写入缓存并设置 TTL。
        
        验证需求：7.5, 7.6
        """
        # Mock Redis client
        storage = {}
        ttl_storage = {}
        
        async def mock_get(key):
            value = storage.get(key)
            return value
        
        async def mock_setex(key, ttl_value, value):
            storage[key] = value
            ttl_storage[key] = ttl_value
        
        mock_redis = AsyncMock()
        mock_redis.get = mock_get
        mock_redis.setex = mock_setex
        
        with patch('redis.asyncio.from_url', return_value=mock_redis):
            cache = CacheLayer()
            
            # 生成缓存键
            cache_key = cache.make_key(model, text)
            
            # 写入缓存
            await cache.set(cache_key, api_result, ttl=ttl)
            
            # 验证数据被写入
            assert cache_key in storage, (
                "缓存数据应该被写入存储"
            )
            
            # 验证 TTL 被设置
            assert cache_key in ttl_storage, (
                "缓存 TTL 应该被设置"
            )
            assert ttl_storage[cache_key] == ttl, (
                f"缓存 TTL 应该是 {ttl}，但实际是 {ttl_storage[cache_key]}"
            )
            
            # 验证可以读取回来
            result = await cache.get(cache_key)
            assert result is not None, (
                "写入缓存后应该能够读取"
            )
            assert result == api_result, (
                f"读取的缓存值与写入的值不符: "
                f"expected={api_result}, got={result}"
            )
            
            await cache.close()
    
    @pytest.mark.property
    @pytest.mark.asyncio
    @given(
        model=st.text(min_size=1, max_size=50),
        text=st.text(min_size=1, max_size=1000),
        api_result=st.dictionaries(
            keys=st.text(min_size=1, max_size=20),
            values=st.one_of(
                st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False),
                st.text(min_size=1, max_size=100),
                st.integers(),
            ),
            min_size=1,
            max_size=10,
        ),
    )
    @settings(max_examples=100)
    async def test_property_12_cache_write_with_default_ttl(
        self, model, text, api_result
    ):
        """
        属性 12：缓存写入完整性（默认 TTL）
        
        对于任何第三方 API 调用成功返回的结果，如果未指定 TTL，
        系统必须使用默认 TTL（7天 = 604800秒）写入缓存。
        
        验证需求：7.6
        """
        # Mock Redis client
        storage = {}
        ttl_storage = {}
        
        async def mock_get(key):
            value = storage.get(key)
            return value
        
        async def mock_setex(key, ttl_value, value):
            storage[key] = value
            ttl_storage[key] = ttl_value
        
        mock_redis = AsyncMock()
        mock_redis.get = mock_get
        mock_redis.setex = mock_setex
        
        with patch('redis.asyncio.from_url', return_value=mock_redis):
            cache = CacheLayer()
            
            # 生成缓存键
            cache_key = cache.make_key(model, text)
            
            # 写入缓存（使用默认 TTL）
            await cache.set(cache_key, api_result)
            
            # 验证数据被写入
            assert cache_key in storage, (
                "缓存数据应该被写入存储"
            )
            
            # 验证使用了默认 TTL（7天 = 604800秒）
            assert cache_key in ttl_storage, (
                "缓存 TTL 应该被设置"
            )
            assert ttl_storage[cache_key] == 604800, (
                f"默认 TTL 应该是 604800 秒（7天），但实际是 {ttl_storage[cache_key]}"
            )
            
            # 验证可以读取回来
            result = await cache.get(cache_key)
            assert result is not None, (
                "写入缓存后应该能够读取"
            )
            assert result == api_result, (
                f"读取的缓存值与写入的值不符: "
                f"expected={api_result}, got={result}"
            )
            
            await cache.close()
    
    @pytest.mark.property
    @pytest.mark.asyncio
    @given(
        model=st.text(min_size=1, max_size=50),
        text=st.text(min_size=1, max_size=1000),
        value1=st.dictionaries(
            keys=st.text(min_size=1, max_size=20),
            values=st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False),
            min_size=1,
            max_size=5,
        ),
        value2=st.dictionaries(
            keys=st.text(min_size=1, max_size=20),
            values=st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False),
            min_size=1,
            max_size=5,
        ),
    )
    @settings(max_examples=100)
    async def test_property_12_cache_overwrite(
        self, model, text, value1, value2
    ):
        """
        属性 12：缓存写入完整性（覆盖写入）
        
        对于任何缓存键，后续的写入必须覆盖之前的值，
        确保缓存始终包含最新的结果。
        
        验证需求：7.5
        """
        # Mock Redis client
        storage = {}
        
        async def mock_get(key):
            value = storage.get(key)
            return value
        
        async def mock_setex(key, ttl_value, value):
            storage[key] = value
        
        mock_redis = AsyncMock()
        mock_redis.get = mock_get
        mock_redis.setex = mock_setex
        
        with patch('redis.asyncio.from_url', return_value=mock_redis):
            cache = CacheLayer()
            
            # 生成缓存键
            cache_key = cache.make_key(model, text)
            
            # 第一次写入
            await cache.set(cache_key, value1)
            
            # 验证第一次写入成功
            result1 = await cache.get(cache_key)
            assert result1 == value1, (
                "第一次写入的值应该能够读取"
            )
            
            # 第二次写入（覆盖）
            await cache.set(cache_key, value2)
            
            # 验证第二次写入覆盖了第一次的值
            result2 = await cache.get(cache_key)
            assert result2 == value2, (
                f"第二次写入应该覆盖第一次的值: "
                f"expected={value2}, got={result2}"
            )
            assert result2 != value1 or value1 == value2, (
                "如果两个值不同，读取的应该是第二次写入的值"
            )
            
            await cache.close()
