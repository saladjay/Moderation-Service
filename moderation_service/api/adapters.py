"""第三方适配器实现示例 - 用于服务模式"""

import logging
from typing import Any

import httpx

from moderation_service.infrastructure.adapters import (
    ThirdPartyAdapter,
    ThirdPartyAPIError,
)
from moderation_service.infrastructure.cache import CacheLayer

logger = logging.getLogger(__name__)


class OpenAIAdapter(ThirdPartyAdapter):
    """
    OpenAI API 适配器示例

    调用 OpenAI 的 Moderation API 或 Chat Completion API 来评估亲密度。
    集成缓存层以降低重复调用成本。

    实现需求：
    - 7.1: 封装第三方审核 API 调用为统一的 Adapter 接口
    - 7.2: 调用第三方 API 前检查缓存

    Examples:
        >>> # 基本使用
        >>> adapter = OpenAIAdapter(api_key="sk-...")
        >>> score = await adapter.get_intimacy_score("你好", {})

        >>> # 使用缓存
        >>> cache = CacheLayer("redis://localhost:6379/0")
        >>> adapter = OpenAIAdapter(api_key="sk-...", cache=cache)
        >>> score = await adapter.get_intimacy_score("你好", {})
    """

    def __init__(
        self,
        api_key: str,
        model: str = "gpt-4",
        base_url: str = "https://api.openai.com/v1",
        cache: CacheLayer | None = None,
        timeout: float = 30.0,
    ):
        """
        初始化 OpenAI 适配器

        Args:
            api_key: OpenAI API 密钥
            model: 使用的模型名称
            base_url: API 基础 URL
            cache: 缓存层实例，如果为 None 则不使用缓存
            timeout: 请求超时时间（秒）
        """
        self.api_key = api_key
        self.model = model
        self.base_url = base_url
        self.cache = cache
        self.timeout = timeout

        # 创建 HTTP 客户端
        self.client = httpx.AsyncClient(
            base_url=base_url,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            timeout=timeout,
        )

        logger.info(f"OpenAIAdapter initialized with model={model}")

    async def get_intimacy_score(
        self, text: str, context: dict[str, Any]
    ) -> float:
        """
        调用 OpenAI API 获取亲密度评分

        实现需求：
        - 7.1: 封装第三方审核 API 调用
        - 7.2: 调用前检查缓存
        - 7.4: 缓存命中时直接返回
        - 7.5: 缓存未命中时调用 API 并写入缓存

        Args:
            text: 待审核文本
            context: 上下文信息，包含用户画像等

        Returns:
            0~1 之间的亲密度评分

        Raises:
            ThirdPartyAPIError: 当 API 调用失败时
        """
        # 1. 检查缓存
        if self.cache:
            cache_key = self.cache.make_key(self.model, text)
            cached_result = await self.cache.get(cache_key)

            if cached_result is not None:
                logger.info(f"Cache hit for text: {text[:50]}...")
                return cached_result.get("score", 0.5)

        # 2. 调用 OpenAI API
        try:
            score = await self._call_openai_api(text, context)

            # 3. 写入缓存
            if self.cache:
                await self.cache.set(
                    cache_key,
                    {"score": score, "model": self.model},
                    ttl=604800,  # 7 天
                )
                logger.info(f"Cached result for text: {text[:50]}...")

            return score

        except Exception as e:
            logger.error(f"OpenAI API call failed: {e}", exc_info=True)
            raise ThirdPartyAPIError(
                message=str(e),
                provider="openai",
                status_code=None,
            )

    async def _call_openai_api(
        self, text: str, context: dict[str, Any]
    ) -> float:
        """
        实际调用 OpenAI API

        使用 Chat Completion API 来评估亲密度。
        构造一个提示词，让模型评估文本的亲密度级别。

        Args:
            text: 待审核文本
            context: 上下文信息

        Returns:
            0~1 之间的亲密度评分

        Raises:
            ThirdPartyAPIError: 当 API 调用失败时
        """
        # 构造提示词
        profile = context.get("profile", {})
        profile_desc = self._format_profile(profile)

        prompt = f"""请评估以下对话内容的亲密度级别（0-100）。

用户画像：
{profile_desc}

对话内容：
{text}

请只返回一个 0-100 之间的数字，表示亲密度评分。
- 0-20: 非常疏远，陌生人之间的对话
- 21-40: 普通朋友之间的对话
- 41-60: 较好朋友之间的对话
- 61-80: 亲密朋友或恋人之间的对话
- 81-100: 非常亲密的恋人之间的对话

只返回数字，不要其他内容。"""

        try:
            # 调用 Chat Completion API
            response = await self.client.post(
                "/chat/completions",
                json={
                    "model": self.model,
                    "messages": [
                        {
                            "role": "system",
                            "content": "你是一个专业的对话亲密度评估助手。",
                        },
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.0,  # 使用确定性输出
                    "max_tokens": 10,
                },
            )

            # 检查响应状态
            if response.status_code != 200:
                raise ThirdPartyAPIError(
                    message=f"API returned status {response.status_code}",
                    provider="openai",
                    status_code=response.status_code,
                )

            # 解析响应
            data = response.json()
            content = data["choices"][0]["message"]["content"].strip()

            # 提取数字
            score_int = int(content)

            # 转换为 0-1 范围
            score = score_int / 100.0

            # 确保在有效范围内
            score = max(0.0, min(1.0, score))

            logger.info(f"OpenAI API returned score: {score}")
            return score

        except httpx.HTTPError as e:
            raise ThirdPartyAPIError(
                message=f"HTTP error: {e}",
                provider="openai",
                status_code=None,
            )
        except (KeyError, ValueError, IndexError) as e:
            raise ThirdPartyAPIError(
                message=f"Failed to parse API response: {e}",
                provider="openai",
                status_code=None,
            )

    def _format_profile(self, profile: dict[str, Any]) -> str:
        """
        格式化用户画像为自然语言描述

        Args:
            profile: 用户画像字典

        Returns:
            自然语言描述
        """
        parts = []

        if "age" in profile:
            parts.append(f"年龄: {profile['age']}")
        if "gender" in profile:
            parts.append(f"性别: {profile['gender']}")
        if "persona" in profile:
            parts.append(f"人设: {profile['persona']}")
        if "intimacy_stage" in profile:
            parts.append(f"亲密阶段: {profile['intimacy_stage']}")

        return "\n".join(parts) if parts else "无画像信息"

    async def close(self) -> None:
        """关闭 HTTP 客户端"""
        await self.client.aclose()
        if self.cache:
            await self.cache.close()


class MockThirdPartyAdapter(ThirdPartyAdapter):
    """
    模拟第三方适配器

    用于测试和开发，不实际调用外部 API。
    返回基于规则的模拟评分。

    Examples:
        >>> adapter = MockThirdPartyAdapter()
        >>> score = await adapter.get_intimacy_score("你好", {})
    """

    def __init__(self, default_score: float = 0.5):
        """
        初始化模拟适配器

        Args:
            default_score: 默认返回的评分
        """
        self.default_score = default_score
        logger.info("MockThirdPartyAdapter initialized")

    async def get_intimacy_score(
        self, text: str, context: dict[str, Any]
    ) -> float:
        """
        返回模拟的亲密度评分

        基于简单规则：
        - 包含"亲爱的"、"宝贝"等词汇 -> 0.8
        - 包含"喜欢"、"爱"等词汇 -> 0.6
        - 其他 -> default_score

        Args:
            text: 待审核文本
            context: 上下文信息

        Returns:
            0~1 之间的亲密度评分
        """
        # 简单的规则匹配
        intimate_keywords = ["亲爱的", "宝贝", "老婆", "老公", "亲亲", "抱抱"]
        love_keywords = ["喜欢", "爱", "想你", "想念"]

        text_lower = text.lower()

        for keyword in intimate_keywords:
            if keyword in text_lower:
                logger.info(f"Mock adapter: found intimate keyword '{keyword}'")
                return 0.8

        for keyword in love_keywords:
            if keyword in text_lower:
                logger.info(f"Mock adapter: found love keyword '{keyword}'")
                return 0.6

        logger.info(f"Mock adapter: using default score {self.default_score}")
        return self.default_score
