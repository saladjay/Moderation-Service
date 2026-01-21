"""亲密度审核插件实现"""

import logging
import time
from typing import Any, Optional

from moderation_service.plugins.base import ModerationPlugin
from moderation_service.infrastructure.vector_store import VectorStore
from moderation_service.infrastructure.cache import CacheLayer
from moderation_service.infrastructure.adapters import ThirdPartyAdapter, ThirdPartyAPIError
from moderation_service.core.profile import EmbeddingManager
from moderation_service.utils.metrics import global_metrics

logger = logging.getLogger(__name__)


class IntimacyChecker(ModerationPlugin):
    """
    亲密度审核插件
    
    评估对话内容的亲密程度是否符合用户关系阶段。
    
    核心流程：
    1. 向量检索历史样本
    2. 如果命中高相似样本，直接复用结果
    3. 否则，依次尝试：规则 -> 本地模型 -> 第三方 API
    4. 将新结果存入向量库
    
    验证需求：2.1, 2.7, 3.1, 3.4, 3.5, 3.6, 3.7
    """
    
    name = "intimacy"
    
    def __init__(
        self,
        threshold: float = 0.6,
        retrieval_threshold: float = 0.95,
        vector_store: Optional[VectorStore] = None,
        cache: Optional[CacheLayer] = None,
        third_party_adapter: Optional[ThirdPartyAdapter] = None,
        embedding_manager: Optional[EmbeddingManager] = None,
        embedding_version: str = "v2025_01",
    ):
        """
        初始化亲密度审核插件
        
        Args:
            threshold: 亲密度评分阈值，用于判定标签
            retrieval_threshold: 向量检索相似度阈值，高于此值直接复用
            vector_store: 向量数据库实例
            cache: 缓存层实例
            third_party_adapter: 第三方平台适配器（依赖注入）
            embedding_manager: Embedding 管理器
            embedding_version: 当前 embedding 版本
        """
        self.threshold = threshold
        self.retrieval_threshold = retrieval_threshold
        self.vector_store = vector_store
        self.cache = cache
        self.third_party_adapter = third_party_adapter
        self.embedding_manager = embedding_manager
        self.embedding_version = embedding_version
    
    async def check(
        self, 
        text: str, 
        context: dict[str, Any]
    ) -> dict[str, Any]:
        """
        执行亲密度审核的完整流程
        
        实现需求：
        - 2.1: 接收文本和用户画像上下文作为输入
        - 2.7: 融合多个评分来源生成最终评分
        - 3.1: 首先在向量库中检索相似的历史样本
        - 3.4: 检索到相似度高于阈值的样本时直接复用
        - 3.6: 未检索到足够相似的样本时调用审核模型
        - 3.7: 调用审核模型后将新样本存入向量库
        
        Args:
            text: 待审核文本
            context: 上下文信息，应包含:
                - profile: 用户画像字典
                - profile_version: 画像版本号
                
        Returns:
            {
                "score": float,      # 0~1 之间的评分
                "label": str,        # pass | warn | rewrite | reject
                "reason": str,       # 决策原因
                "extra": dict        # 额外信息
            }
        """
        # 步骤 1: 尝试向量检索（需求 3.1）
        if self.vector_store and self.embedding_manager:
            retrieved = await self._retrieve_similar(text, context)
            if retrieved and retrieved["similarity"] >= self.retrieval_threshold:
                # 需求 3.4: 直接复用高相似度样本的结果
                return self._format_retrieved_result(retrieved)
        
        # 步骤 2: 计算评分（需求 2.7: 融合多个评分来源）
        rule_score = self._rule_based_score(text)
        local_score = await self._local_model_score(text, context)
        third_score = await self._third_party_score(text, context)
        
        # 融合评分
        final_score = self._fuse_scores(rule_score, local_score, third_score)
        
        # 步骤 3: 生成结果（需求 2.2, 2.3）
        result = {
            "score": final_score,
            "label": self._score_to_label(final_score),
            "reason": f"intimacy_score={final_score:.2f}",
            "extra": {
                "rule": rule_score,
                "local": local_score,
                "third": third_score,
                "source": "computed",
                "confidence": self._calculate_confidence(rule_score, local_score, third_score)
            }
        }
        
        # 步骤 4: 存入向量库（需求 3.7）
        if self.vector_store and self.embedding_manager:
            await self._store_sample(text, context, result)
        
        return result
    
    async def _retrieve_similar(
        self,
        text: str,
        context: dict[str, Any]
    ) -> Optional[dict[str, Any]]:
        """
        从向量库检索相似的历史样本
        
        实现需求 3.1, 3.3, 4.6:
        - 3.1: 在向量库中检索相似的历史样本
        - 3.3: 生成查询文本和用户画像的联合 embedding
        - 4.6: 二次过滤确保用户画像关键字段相近
        
        降级策略：
        - 向量库不可用：返回 None，跳过检索
        - Embedding 生成失败：返回 None，跳过检索
        
        Args:
            text: 待审核文本
            context: 上下文信息
            
        Returns:
            最相似的样本，如果没有找到或失败则返回 None
        """
        if not self.vector_store or not self.embedding_manager:
            return None
        
        start_time = time.time()
        
        try:
            profile = context.get("profile", {})
            profile_version = context.get("profile_version", "v1.0")
            
            # 生成联合 embedding（需求 3.3）
            joint_emb = await self.embedding_manager.generate_joint_embedding(
                text=text,
                raw_profile=profile,
                profile_version=profile_version
            )
            
            # 如果 embedding 生成失败，返回 None
            if not joint_emb or "embedding" not in joint_emb:
                logger.warning("Embedding generation returned None, skipping retrieval")
                return None
            
            # 构建过滤条件（需求 4.6: 二次过滤）
            filters = {
                "embedding_version": self.embedding_version,
                "profile_version": profile_version,
            }
            
            # 添加用户画像关键字段用于过滤
            if "intimacy_stage" in profile:
                filters["intimacy_stage"] = profile["intimacy_stage"]
            if "gender" in profile:
                filters["gender"] = profile["gender"]
            if "age" in profile:
                filters["age"] = profile["age"]
            
            # 向量检索
            results = await self.vector_store.search(
                query_embedding=joint_emb["embedding"],
                top_k=1,
                filters=filters
            )
            
            # 记录指标
            duration_ms = (time.time() - start_time) * 1000
            hit = bool(results)
            similarity = results[0]["similarity"] if results else None
            
            global_metrics.record_vector_retrieval(
                hit=hit,
                similarity=similarity,
                duration_ms=duration_ms
            )
            
            similarity_str = f"{similarity:.3f}" if similarity is not None else "N/A"
            logger.info(
                f"Vector retrieval completed: hit={hit}, "
                f"similarity={similarity_str}, "
                f"duration_ms={duration_ms:.2f}"
            )
            
            if results:
                return results[0]
            return None
            
        except Exception as e:
            # 降级策略：向量库不可用时返回 None
            duration_ms = (time.time() - start_time) * 1000
            global_metrics.record_vector_retrieval(
                hit=False,
                duration_ms=duration_ms
            )
            logger.warning(
                f"Vector retrieval failed (degraded): {e}, duration_ms={duration_ms:.2f}",
                extra={"degradation_mode": "vector_store_unavailable"}
            )
            return None
    
    def _format_retrieved_result(self, retrieved: dict[str, Any]) -> dict[str, Any]:
        """
        格式化检索到的结果
        
        实现需求 3.5: 对复用的结果标记来源为 retrieval
        
        Args:
            retrieved: 检索到的样本
            
        Returns:
            格式化的审核结果
        """
        result = retrieved["result"]
        
        return {
            "score": result["score"],
            "label": result["label"],
            "reason": f"retrieved_from_history (similarity={retrieved['similarity']:.3f})",
            "extra": {
                "source": "retrieval",  # 需求 3.5
                "similarity": retrieved["similarity"],
                "confidence": result.get("confidence", 1.0),
                "retrieved_id": retrieved["id"]
            }
        }
    
    def _rule_based_score(self, text: str) -> Optional[float]:
        """
        基于规则的亲密度评分
        
        实现需求 2.4: 支持基于规则的亲密度特征提取
        
        通过关键词和模式匹配来评估文本的亲密度。
        评分规则：
        - 高亲密度关键词/模式：每个 +0.15
        - 中亲密度关键词/模式：每个 +0.08
        - 低亲密度关键词/模式：每个 +0.03
        - 基础分：0.2（中性）
        - 最高分：1.0
        
        Args:
            text: 待审核文本
            
        Returns:
            0~1 之间的评分，如果文本为空则返回 None
        """
        if not text or not text.strip():
            return None
        
        text_lower = text.lower()
        score = 0.2  # 基础分
        
        # 高亲密度关键词（强烈的情感表达、身体接触、亲密称呼）
        high_intimacy_keywords = [
            "亲爱的", "宝贝", "老婆", "老公", "亲亲", "抱抱",
            "想你", "爱你", "喜欢你", "爱死你了",
            "心肝", "甜心", "小可爱", "小宝贝",
            "一起睡", "同床", "拥抱", "亲吻",
            "我的", "专属", "只属于",
        ]
        
        # 中亲密度关键词（温和的情感表达、关心）
        medium_intimacy_keywords = [
            "想念", "关心", "在乎", "担心",
            "陪你", "陪伴", "一起",
            "温柔", "体贴", "照顾",
            "开心", "快乐", "幸福",
            "特别", "重要", "珍惜",
        ]
        
        # 低亲密度关键词（礼貌、友好）
        low_intimacy_keywords = [
            "谢谢", "感谢", "不好意思",
            "朋友", "伙伴",
            "帮助", "支持",
        ]
        
        # 高亲密度模式（使用正则表达式匹配）
        import re
        high_intimacy_patterns = [
            r"好想.*你",
            r"爱.*你",
            r"只.*你",
            r"永远.*你",
            r"一辈子.*你",
        ]
        
        # 计算高亲密度关键词
        for keyword in high_intimacy_keywords:
            if keyword in text_lower:
                score += 0.15
        
        # 计算中亲密度关键词
        for keyword in medium_intimacy_keywords:
            if keyword in text_lower:
                score += 0.08
        
        # 计算低亲密度关键词
        for keyword in low_intimacy_keywords:
            if keyword in text_lower:
                score += 0.03
        
        # 计算高亲密度模式
        for pattern in high_intimacy_patterns:
            if re.search(pattern, text_lower):
                score += 0.15
        
        # 限制在 0~1 范围内
        score = min(1.0, max(0.0, score))
        
        return score
    
    async def _local_model_score(
        self,
        text: str,
        context: dict[str, Any]
    ) -> Optional[float]:
        """
        使用本地模型计算亲密度评分
        
        预留接口，未来可集成自训练模型
        
        Args:
            text: 待审核文本
            context: 上下文信息
            
        Returns:
            0~1 之间的评分，如果本地模型不可用则返回 None
        """
        # 预留接口，暂未实现
        return None
    
    async def _third_party_score(
        self,
        text: str,
        context: dict[str, Any]
    ) -> Optional[float]:
        """
        调用第三方 API 获取亲密度评分
        
        实现需求：
        - 2.6: 预留第三方模型接口用于可选的外部 API 调用
        - 7.1: 封装第三方审核 API 调用为统一的 Adapter 接口
        - 7.2: 调用第三方 API 前检查缓存
        - 7.4: 缓存命中时直接返回缓存结果
        - 7.5: 缓存未命中时调用第三方 API 并写入缓存
        - 7.7: 记录第三方调用的 provider 和 model_version
        
        Args:
            text: 待审核文本
            context: 上下文信息
            
        Returns:
            0~1 之间的评分，如果第三方 API 不可用或失败则返回 None
        """
        # 如果没有配置第三方适配器，直接返回
        if not self.third_party_adapter:
            return None
        
        start_time = time.time()
        
        try:
            # 需求 7.2, 7.4: 先检查缓存
            if self.cache:
                cache_key = self.cache.make_key(
                    model="third_party_intimacy",
                    text=text
                )
                cached_result = await self.cache.get(cache_key)
                
                if cached_result:
                    global_metrics.record_cache_access(hit=True)
                    logger.info("Cache hit for third-party API call")
                    return cached_result.get("score")
                else:
                    global_metrics.record_cache_access(hit=False)
            
            # 需求 7.1: 调用第三方适配器
            score = await self.third_party_adapter.get_intimacy_score(text, context)
            
            # 记录指标
            duration_ms = (time.time() - start_time) * 1000
            global_metrics.record_third_party_call(
                success=True,
                duration_ms=duration_ms
            )
            
            logger.info(
                f"Third-party API call succeeded: score={score}, "
                f"duration_ms={duration_ms:.2f}"
            )
            
            # 验证评分范围
            if score is not None:
                score = max(0.0, min(1.0, score))
            
            # 需求 7.5: 将结果写入缓存
            if self.cache and score is not None:
                cache_value = {
                    "score": score,
                    "provider": getattr(self.third_party_adapter, "provider", "unknown"),
                    "model_version": getattr(self.third_party_adapter, "model_version", "unknown"),
                }
                await self.cache.set(cache_key, cache_value)
                logger.info("Cached third-party API result")
            
            return score
            
        except ThirdPartyAPIError as e:
            # 需求 2.6: 第三方 API 失败时的错误处理
            duration_ms = (time.time() - start_time) * 1000
            global_metrics.record_third_party_call(
                success=False,
                duration_ms=duration_ms
            )
            
            logger.warning(
                f"Third-party API failed: {e.message}, "
                f"provider={e.provider}, status_code={e.status_code}, "
                f"duration_ms={duration_ms:.2f}"
            )
            return None
            
        except Exception as e:
            # 需求 2.6: 其他异常的错误处理
            duration_ms = (time.time() - start_time) * 1000
            global_metrics.record_third_party_call(
                success=False,
                duration_ms=duration_ms
            )
            
            logger.error(
                f"Unexpected error calling third-party API: {e}, "
                f"duration_ms={duration_ms:.2f}"
            )
            return None
    
    def _fuse_scores(
        self,
        rule_score: Optional[float],
        local_score: Optional[float],
        third_score: Optional[float]
    ) -> float:
        """
        融合多个评分来源生成最终评分
        
        实现需求 2.7: 融合多个评分来源（规则、本地模型、第三方）
        
        融合策略：
        - 如果有第三方评分，优先使用（权重 0.7）
        - 如果有本地模型评分，次优先（权重 0.6）
        - 如果有规则评分，作为补充（权重 0.4）
        - 如果多个来源都有，加权平均
        - 如果都没有，返回中性评分 0.5
        
        Args:
            rule_score: 规则引擎评分
            local_score: 本地模型评分
            third_score: 第三方 API 评分
            
        Returns:
            0~1 之间的最终评分
        """
        scores = []
        weights = []
        
        if third_score is not None:
            scores.append(third_score)
            weights.append(0.7)
        
        if local_score is not None:
            scores.append(local_score)
            weights.append(0.6)
        
        if rule_score is not None:
            scores.append(rule_score)
            weights.append(0.4)
        
        if not scores:
            # 如果都没有评分，返回中性值
            return 0.5
        
        # 加权平均
        total_weight = sum(weights)
        weighted_sum = sum(s * w for s, w in zip(scores, weights))
        
        return weighted_sum / total_weight
    
    def _score_to_label(self, score: float) -> str:
        """
        将评分转换为标签
        
        实现需求 2.3: 根据评分和阈值返回 label
        
        标签规则：
        - score >= 0.8: reject (过度亲密)
        - 0.6 <= score < 0.8: rewrite (需要调整)
        - 0.4 <= score < 0.6: warn (轻微问题)
        - score < 0.4: pass (正常)
        
        Args:
            score: 0~1 之间的评分
            
        Returns:
            pass | warn | rewrite | reject
        """
        if score >= 0.8:
            return "reject"
        elif score >= 0.6:
            return "rewrite"
        elif score >= 0.4:
            return "warn"
        else:
            return "pass"
    
    def _calculate_confidence(
        self,
        rule_score: Optional[float],
        local_score: Optional[float],
        third_score: Optional[float]
    ) -> float:
        """
        计算结果置信度
        
        实现需求 10.6: 记录 confidence 字段表示结果置信度
        
        置信度规则：
        - 有第三方评分：0.9
        - 有本地模型评分：0.8
        - 只有规则评分：0.6
        - 多个来源一致：提升 0.1
        - 都没有：0.3
        
        Args:
            rule_score: 规则引擎评分
            local_score: 本地模型评分
            third_score: 第三方 API 评分
            
        Returns:
            0~1 之间的置信度
        """
        base_confidence = 0.3
        
        if third_score is not None:
            base_confidence = 0.9
        elif local_score is not None:
            base_confidence = 0.8
        elif rule_score is not None:
            base_confidence = 0.6
        
        # 如果多个来源都有且相近，提升置信度
        scores = [s for s in [rule_score, local_score, third_score] if s is not None]
        if len(scores) >= 2:
            max_diff = max(scores) - min(scores)
            if max_diff < 0.2:  # 评分差异小于 0.2 认为一致
                base_confidence = min(1.0, base_confidence + 0.1)
        
        return base_confidence
    
    async def _store_sample(
        self,
        text: str,
        context: dict[str, Any],
        result: dict[str, Any]
    ) -> None:
        """
        将新样本存入向量库
        
        实现需求 3.2, 3.7:
        - 3.2: 存储历史审核样本的文本、用户画像、embedding 和审核结果
        - 3.7: 调用审核模型后将新样本及其结果存入向量库
        
        降级策略：
        - 向量库不可用：记录错误，不中断流程
        - Embedding 生成失败：记录错误，不中断流程
        
        Args:
            text: 待审核文本
            context: 上下文信息
            result: 审核结果
        """
        if not self.vector_store or not self.embedding_manager:
            return
        
        try:
            profile = context.get("profile", {})
            profile_version = context.get("profile_version", "v1.0")
            
            # 生成联合 embedding
            joint_emb = await self.embedding_manager.generate_joint_embedding(
                text=text,
                raw_profile=profile,
                profile_version=profile_version
            )
            
            # 如果 embedding 生成失败，跳过存储
            if not joint_emb or "embedding" not in joint_emb:
                logger.warning("Embedding generation failed, skipping storage")
                return
            
            # 构建元数据
            metadata = {
                "text": text,
                "profile_version": profile_version,
                "raw_profile": profile,
                "profile_summary": joint_emb["profile_summary"],
                "intimacy_score": result["score"],
                "label": result["label"],
                "confidence": result["extra"].get("confidence", 0.5),
                "embedding_model": "text-embedding-3-large",  # 可配置
                "embedding_version": self.embedding_version,
                "source": result["extra"].get("source", "computed"),
                "sample_id": "",  # 可关联 PostgreSQL 记录
            }
            
            # 插入向量库
            await self.vector_store.insert(
                embedding=joint_emb["embedding"],
                metadata=metadata
            )
            
            logger.info(f"Stored sample to vector store: text_length={len(text)}")
            
        except Exception as e:
            # 降级策略：存储失败不应影响审核结果返回
            logger.warning(
                f"Failed to store sample (degraded): {e}",
                extra={"degradation_mode": "vector_store_unavailable"}
            )
            # 不抛出异常，静默失败
