"""数据库模型与访问层"""

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Union

from sqlalchemy import (
    JSON,
    Column,
    DateTime,
    Float,
    Index,
    String,
    Text,
    create_engine,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.engine import Engine
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    """SQLAlchemy 声明式基类"""

    pass


class IntimacySample(Base):
    """亲密度审核样本表"""

    __tablename__ = "intimacy_samples"

    # 主键
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # 输入
    text = Column(Text, nullable=False, comment="待审核文本")
    profile_version = Column(String(16), nullable=False, comment="用户画像版本")
    raw_profile = Column(JSON, nullable=False, comment="原始用户画像 JSON")
    profile_summary = Column(Text, nullable=False, comment="用户画像自然语言摘要")

    # 输出
    intimacy_score = Column(Float, nullable=False, comment="亲密度评分 0-1")
    label = Column(String(16), nullable=False, comment="审核标签: pass/warn/rewrite/reject")
    confidence = Column(Float, nullable=True, comment="结果置信度")

    # 元数据
    embedding_model = Column(String(64), nullable=False, comment="Embedding 模型名称")
    embedding_version = Column(String(32), nullable=False, comment="Embedding 版本")
    model_provider = Column(String(32), nullable=True, comment="模型提供商")
    model_version = Column(String(64), nullable=True, comment="模型版本")
    source = Column(
        String(32),
        nullable=False,
        comment="结果来源: retrieval/third_party/local_model/rule",
    )

    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow, comment="创建时间")

    # 索引
    __table_args__ = (
        Index("idx_profile_version", "profile_version"),
        Index("idx_embedding_version", "embedding_version"),
        Index("idx_created_at", "created_at"),
        Index("idx_label", "label"),
        Index("idx_source", "source"),
    )

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "id": str(self.id),
            "text": self.text,
            "profile_version": self.profile_version,
            "raw_profile": self.raw_profile,
            "profile_summary": self.profile_summary,
            "intimacy_score": self.intimacy_score,
            "label": self.label,
            "confidence": self.confidence,
            "embedding_model": self.embedding_model,
            "embedding_version": self.embedding_version,
            "model_provider": self.model_provider,
            "model_version": self.model_version,
            "source": self.source,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class DatabaseManager:
    """数据库管理器"""

    def __init__(self, database_url: str, async_mode: bool = False):
        """
        初始化数据库管理器

        Args:
            database_url: 数据库连接 URL
            async_mode: 是否使用异步模式
        """
        self.database_url = database_url
        self.async_mode = async_mode
        self.engine: Union[Engine, AsyncEngine]
        self.session_factory: Union[sessionmaker[Session], async_sessionmaker[AsyncSession]]

        if async_mode:
            # 异步引擎
            self.engine = create_async_engine(
                database_url.replace("postgresql://", "postgresql+asyncpg://"),
                echo=False,
                pool_pre_ping=True,
            )
            self.session_factory = async_sessionmaker(
                self.engine, class_=AsyncSession, expire_on_commit=False
            )
        else:
            # 同步引擎
            self.engine = create_engine(database_url, echo=False, pool_pre_ping=True)
            self.session_factory = sessionmaker(self.engine, class_=Session, expire_on_commit=False)

    async def create_tables(self) -> None:
        """创建所有表（异步）"""
        if self.async_mode:
            if isinstance(self.engine, AsyncEngine):
                async with self.engine.begin() as conn:
                    await conn.run_sync(Base.metadata.create_all)
        else:
            if isinstance(self.engine, Engine):
                Base.metadata.create_all(self.engine)

    def create_tables_sync(self) -> None:
        """创建所有表（同步）"""
        if isinstance(self.engine, Engine):
            Base.metadata.create_all(self.engine)

    async def drop_tables(self) -> None:
        """删除所有表（异步）"""
        if self.async_mode:
            if isinstance(self.engine, AsyncEngine):
                async with self.engine.begin() as conn:
                    await conn.run_sync(Base.metadata.drop_all)
        else:
            if isinstance(self.engine, Engine):
                Base.metadata.drop_all(self.engine)

    def drop_tables_sync(self) -> None:
        """删除所有表（同步）"""
        if isinstance(self.engine, Engine):
            Base.metadata.drop_all(self.engine)

    def get_session(self) -> Session:
        """获取同步会话"""
        if self.async_mode:
            raise RuntimeError("Cannot get sync session in async mode")
        if isinstance(self.session_factory, sessionmaker):
            return self.session_factory()
        raise RuntimeError("Session factory is not configured for sync mode")

    def get_async_session(self) -> AsyncSession:
        """获取异步会话"""
        if not self.async_mode:
            raise RuntimeError("Cannot get async session in sync mode")
        if isinstance(self.session_factory, async_sessionmaker):
            return self.session_factory()
        raise RuntimeError("Session factory is not configured for async mode")


class SampleRepository:
    """样本数据访问层"""

    def __init__(self, db_manager: DatabaseManager):
        """
        初始化样本仓库

        Args:
            db_manager: 数据库管理器
        """
        self.db_manager = db_manager

    async def insert_sample(
        self,
        text: str,
        profile_version: str,
        raw_profile: Dict[str, Any],
        profile_summary: str,
        intimacy_score: float,
        label: str,
        embedding_model: str,
        embedding_version: str,
        source: str,
        confidence: Optional[float] = None,
        model_provider: Optional[str] = None,
        model_version: Optional[str] = None,
    ) -> str:
        """
        插入新样本

        Args:
            text: 待审核文本
            profile_version: 用户画像版本
            raw_profile: 原始用户画像
            profile_summary: 用户画像摘要
            intimacy_score: 亲密度评分
            label: 审核标签
            embedding_model: Embedding 模型
            embedding_version: Embedding 版本
            source: 结果来源
            confidence: 置信度
            model_provider: 模型提供商
            model_version: 模型版本

        Returns:
            样本 ID
        """
        sample = IntimacySample(
            text=text,
            profile_version=profile_version,
            raw_profile=raw_profile,
            profile_summary=profile_summary,
            intimacy_score=intimacy_score,
            label=label,
            confidence=confidence,
            embedding_model=embedding_model,
            embedding_version=embedding_version,
            model_provider=model_provider,
            model_version=model_version,
            source=source,
        )

        if self.db_manager.async_mode:
            async with self.db_manager.get_async_session() as session:
                session.add(sample)
                await session.commit()
                await session.refresh(sample)
                return str(sample.id)
        else:
            with self.db_manager.get_session() as session:
                session.add(sample)
                session.commit()
                session.refresh(sample)
                return str(sample.id)

    def insert_sample_sync(
        self,
        text: str,
        profile_version: str,
        raw_profile: Dict[str, Any],
        profile_summary: str,
        intimacy_score: float,
        label: str,
        embedding_model: str,
        embedding_version: str,
        source: str,
        confidence: Optional[float] = None,
        model_provider: Optional[str] = None,
        model_version: Optional[str] = None,
    ) -> str:
        """
        插入新样本（同步版本）

        Args:
            text: 待审核文本
            profile_version: 用户画像版本
            raw_profile: 原始用户画像
            profile_summary: 用户画像摘要
            intimacy_score: 亲密度评分
            label: 审核标签
            embedding_model: Embedding 模型
            embedding_version: Embedding 版本
            source: 结果来源
            confidence: 置信度
            model_provider: 模型提供商
            model_version: 模型版本

        Returns:
            样本 ID
        """
        sample = IntimacySample(
            text=text,
            profile_version=profile_version,
            raw_profile=raw_profile,
            profile_summary=profile_summary,
            intimacy_score=intimacy_score,
            label=label,
            confidence=confidence,
            embedding_model=embedding_model,
            embedding_version=embedding_version,
            model_provider=model_provider,
            model_version=model_version,
            source=source,
        )

        with self.db_manager.get_session() as session:
            session.add(sample)
            session.commit()
            session.refresh(sample)
            return str(sample.id)

    async def get_sample_by_id(self, sample_id: str) -> Optional[Dict[str, Any]]:
        """
        根据 ID 查询样本

        Args:
            sample_id: 样本 ID

        Returns:
            样本字典，如果不存在返回 None
        """
        if self.db_manager.async_mode:
            async with self.db_manager.get_async_session() as session:
                result = await session.get(IntimacySample, uuid.UUID(sample_id))
                return result.to_dict() if result else None
        else:
            with self.db_manager.get_session() as session:
                result = session.get(IntimacySample, uuid.UUID(sample_id))
                return result.to_dict() if result else None

    def get_sample_by_id_sync(self, sample_id: str) -> Optional[Dict[str, Any]]:
        """
        根据 ID 查询样本（同步版本）

        Args:
            sample_id: 样本 ID

        Returns:
            样本字典，如果不存在返回 None
        """
        with self.db_manager.get_session() as session:
            result = session.get(IntimacySample, uuid.UUID(sample_id))
            return result.to_dict() if result else None

    async def query_samples(
        self,
        embedding_version: Optional[str] = None,
        profile_version: Optional[str] = None,
        label: Optional[str] = None,
        source: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        """
        查询样本列表

        Args:
            embedding_version: Embedding 版本过滤
            profile_version: 用户画像版本过滤
            label: 标签过滤
            source: 来源过滤
            limit: 返回数量限制
            offset: 偏移量

        Returns:
            样本列表
        """
        if self.db_manager.async_mode:
            async with self.db_manager.get_async_session() as session:
                from sqlalchemy import select

                query = select(IntimacySample)

                if embedding_version:
                    query = query.where(IntimacySample.embedding_version == embedding_version)
                if profile_version:
                    query = query.where(IntimacySample.profile_version == profile_version)
                if label:
                    query = query.where(IntimacySample.label == label)
                if source:
                    query = query.where(IntimacySample.source == source)

                query = query.order_by(IntimacySample.created_at.desc())
                query = query.limit(limit).offset(offset)

                result = await session.execute(query)
                samples = result.scalars().all()
                return [sample.to_dict() for sample in samples]
        else:
            with self.db_manager.get_session() as session:
                from sqlalchemy import select

                query = select(IntimacySample)

                if embedding_version:
                    query = query.where(IntimacySample.embedding_version == embedding_version)
                if profile_version:
                    query = query.where(IntimacySample.profile_version == profile_version)
                if label:
                    query = query.where(IntimacySample.label == label)
                if source:
                    query = query.where(IntimacySample.source == source)

                query = query.order_by(IntimacySample.created_at.desc())
                query = query.limit(limit).offset(offset)

                result = session.execute(query)
                samples = result.scalars().all()
                return [sample.to_dict() for sample in samples]

    def query_samples_sync(
        self,
        embedding_version: Optional[str] = None,
        profile_version: Optional[str] = None,
        label: Optional[str] = None,
        source: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        """
        查询样本列表（同步版本）

        Args:
            embedding_version: Embedding 版本过滤
            profile_version: 用户画像版本过滤
            label: 标签过滤
            source: 来源过滤
            limit: 返回数量限制
            offset: 偏移量

        Returns:
            样本列表
        """
        with self.db_manager.get_session() as session:
            from sqlalchemy import select

            query = select(IntimacySample)

            if embedding_version:
                query = query.where(IntimacySample.embedding_version == embedding_version)
            if profile_version:
                query = query.where(IntimacySample.profile_version == profile_version)
            if label:
                query = query.where(IntimacySample.label == label)
            if source:
                query = query.where(IntimacySample.source == source)

            query = query.order_by(IntimacySample.created_at.desc())
            query = query.limit(limit).offset(offset)

            result = session.execute(query)
            samples = result.scalars().all()
            return [sample.to_dict() for sample in samples]

    async def count_samples(
        self,
        embedding_version: Optional[str] = None,
        profile_version: Optional[str] = None,
        label: Optional[str] = None,
        source: Optional[str] = None,
    ) -> int:
        """
        统计样本数量

        Args:
            embedding_version: Embedding 版本过滤
            profile_version: 用户画像版本过滤
            label: 标签过滤
            source: 来源过滤

        Returns:
            样本数量
        """
        if self.db_manager.async_mode:
            async with self.db_manager.get_async_session() as session:
                from sqlalchemy import func, select

                query = select(func.count(IntimacySample.id))

                if embedding_version:
                    query = query.where(IntimacySample.embedding_version == embedding_version)
                if profile_version:
                    query = query.where(IntimacySample.profile_version == profile_version)
                if label:
                    query = query.where(IntimacySample.label == label)
                if source:
                    query = query.where(IntimacySample.source == source)

                result = await session.execute(query)
                return result.scalar() or 0
        else:
            with self.db_manager.get_session() as session:
                from sqlalchemy import func, select

                query = select(func.count(IntimacySample.id))

                if embedding_version:
                    query = query.where(IntimacySample.embedding_version == embedding_version)
                if profile_version:
                    query = query.where(IntimacySample.profile_version == profile_version)
                if label:
                    query = query.where(IntimacySample.label == label)
                if source:
                    query = query.where(IntimacySample.source == source)

                result = session.execute(query)
                return result.scalar() or 0

    def count_samples_sync(
        self,
        embedding_version: Optional[str] = None,
        profile_version: Optional[str] = None,
        label: Optional[str] = None,
        source: Optional[str] = None,
    ) -> int:
        """
        统计样本数量（同步版本）

        Args:
            embedding_version: Embedding 版本过滤
            profile_version: 用户画像版本过滤
            label: 标签过滤
            source: 来源过滤

        Returns:
            样本数量
        """
        with self.db_manager.get_session() as session:
            from sqlalchemy import func, select

            query = select(func.count(IntimacySample.id))

            if embedding_version:
                query = query.where(IntimacySample.embedding_version == embedding_version)
            if profile_version:
                query = query.where(IntimacySample.profile_version == profile_version)
            if label:
                query = query.where(IntimacySample.label == label)
            if source:
                query = query.where(IntimacySample.source == source)

            result = session.execute(query)
            return result.scalar() or 0
