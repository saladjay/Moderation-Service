# 设计文档

## 概述

Moderation Service 是一个可扩展的内容审核库，采用 Python 实现，可作为依赖库集成到服务端程序中。该库通过可插拔的审核管道架构，支持多维度内容质量检查。核心创新在于使用向量检索技术复用历史审核结果，显著降低第三方 API 调用成本，同时保持高准确率。

当前重点实现亲密度审核（Intimacy Moderation），评估对话内容的亲密程度是否符合用户关系阶段。系统架构天然支持未来扩展至拟人度审核、安全内容审核等其他维度。

### 部署模式

该系统支持两种部署模式，可根据实际需求选择：

1. **库模式（Library Mode）**：作为 Python 包集成到服务端程序中
   - 服务端程序通过依赖注入提供第三方平台接口的实现
   - 直接在进程内调用，无网络开销
   - 更灵活的配置和扩展
   - 适合单体应用或需要深度定制的场景

2. **服务模式（Service Mode）**：作为独立的 FastAPI 微服务部署
   - 适合多个服务共享审核能力
   - 通过 HTTP API 调用
   - 独立扩展和部署
   - 适合微服务架构

**两种模式可以共存**：核心审核逻辑相同，只是调用接口不同。

### 核心设计理念

1. **检索增强审核（RAG for Moderation）**：优先从历史样本中检索相似案例，只在必要时调用审核模型
2. **语义连续性**：通过联合 embedding（文本 + 用户画像）确保检索的语义相关性
3. **版本化演进**：用户画像 Schema 和 Embedding 模型均支持版本化，确保长期可维护性
4. **自举学习循环**：每次第三方调用的结果都会反哺向量库，系统越用越准、越用越便宜
5. **依赖注入**：第三方平台接口通过依赖注入提供，由服务端程序实现

## 架构

### 系统架构图

#### 库模式调用（Library Mode）

```mermaid
graph TB
    ServiceApp[服务端程序] --> ModerationLib[Moderation Library]
    
    ModerationLib --> Router[维度路由器]
    Router --> Pipeline[管道执行器]
    
    Pipeline --> VectorRetrieval[向量检索模块]
    VectorRetrieval --> VectorDB[(向量数据库<br/>Qdrant)]
    
    Pipeline --> IntimacyChecker[亲密度审核插件]
    IntimacyChecker --> RuleEngine[规则引擎]
    IntimacyChecker --> LocalModel[本地模型<br/>可选]
    IntimacyChecker --> ThirdPartyAdapter[第三方适配器接口]
    
    ServiceApp -.实现.-> ThirdPartyAdapter
    ServiceApp --> ThirdPartyAPI[第三方平台 API]
    
    IntimacyChecker --> Cache[(Redis 缓存)]
    
    Pipeline --> PolicyEngine[策略引擎]
    PolicyEngine --> Response[审核结果]
    
    Response --> Storage[(PostgreSQL<br/>元数据存储)]
    Response --> VectorDB
```

#### 服务模式调用（Service Mode）

```mermaid
graph TB
    Client[客户端应用] -->|HTTP POST| API[FastAPI 路由层]
    DialogService[对话生成服务] -->|HTTP POST| API
    ContentService[内容生成服务] -->|HTTP POST| API
    OtherServices[其他微服务] -->|HTTP POST| API
    
    API --> ModerationLib[Moderation Library Core]
    
    ModerationLib --> Router[维度路由器]
    Router --> Pipeline[管道执行器]
    
    Pipeline --> VectorRetrieval[向量检索模块]
    VectorRetrieval --> VectorDB[(向量数据库<br/>Qdrant)]
    
    Pipeline --> IntimacyChecker[亲密度审核插件]
    IntimacyChecker --> RuleEngine[规则引擎]
    IntimacyChecker --> LocalModel[本地模型<br/>可选]
    IntimacyChecker --> ThirdPartyClient[第三方客户端]
    
    ThirdPartyClient --> ThirdPartyAPI[第三方平台 API]
    ThirdPartyClient --> Cache[(Redis 缓存)]
    
    Pipeline --> PolicyEngine[策略引擎]
    PolicyEngine --> Response[审核结果]
    
    Response --> Storage[(PostgreSQL<br/>元数据存储)]
    Response --> VectorDB
```

### 分层架构

```
┌─────────────────────────────────────────┐
│         API Layer (FastAPI)             │
│  - 路由定义                              │
│  - 请求验证                              │
│  - 响应序列化                            │
└─────────────────────────────────────────┘
                  ↓
┌─────────────────────────────────────────┐
│         Service Layer                   │
│  - Pipeline Executor                    │
│  - Policy Engine                        │
│  - Dimension Router                     │
└─────────────────────────────────────────┘
                  ↓
┌─────────────────────────────────────────┐
│         Plugin Layer                    │
│  - Intimacy Checker                     │
│  - Safety Checker (未来)                │
│  - Anthro Checker (未来)                │
└─────────────────────────────────────────┘
                  ↓
┌─────────────────────────────────────────┐
│         Infrastructure Layer            │
│  - Vector Store (Qdrant)                │
│  - Cache (Redis)                        │
│  - Database (PostgreSQL)                │
│  - Third-party Clients                  │
└─────────────────────────────────────────┘
```

## 组件与接口

### 1. ModerationPlugin 抽象接口

所有审核插件必须实现的统一接口：

```python
from abc import ABC, abstractmethod
from typing import Dict, Any

class ModerationPlugin(ABC):
    """审核插件抽象基类"""
    
    name: str  # 插件名称，如 "intimacy"
    
    @abstractmethod
    async def check(
        self, 
        text: str, 
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        执行审核检查
        
        Args:
            text: 待审核文本
            context: 上下文信息，包含用户画像等
            
        Returns:
            {
                "score": float,      # 0~1 之间的评分
                "label": str,        # pass | warn | rewrite | reject
                "reason": str,       # 决策原因
                "extra": dict        # 额外信息
            }
        """
        pass
```


### 2. IntimacyChecker 实现

亲密度审核插件的核心实现，包含完整的检索-计算-存储流程：

```python
class IntimacyChecker(ModerationPlugin):
    """亲密度审核插件"""
    
    name = "intimacy"
    
    def __init__(
        self,
        threshold: float = 0.6,
        vector_store: VectorStore = None,
        cache: CacheLayer = None,
        third_party_adapter: Optional[ThirdPartyAdapter] = None  # 依赖注入
    ):
        self.threshold = threshold
        self.vector_store = vector_store
        self.cache = cache
        self.third_party_adapter = third_party_adapter
        
    async def check(
        self, 
        text: str, 
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        执行亲密度审核的完整流程：
        1. 向量检索历史样本
        2. 如果命中高相似样本，直接复用结果
        3. 否则，依次尝试：规则 -> 本地模型 -> 第三方 API
        4. 将新结果存入向量库
        """
        
        # 步骤 1: 尝试向量检索
        if self.vector_store:
            retrieved = await self._retrieve_similar(text, context)
            if retrieved and retrieved["similarity"] >= 0.95:
                return self._format_retrieved_result(retrieved)
        
        # 步骤 2: 计算评分
        rule_score = self._rule_based_score(text)
        local_score = await self._local_model_score(text, context)
        third_score = await self._third_party_score(text, context)
        
        final_score = self._fuse_scores(rule_score, local_score, third_score)
        
        # 步骤 3: 生成结果
        result = {
            "score": final_score,
            "label": self._score_to_label(final_score),
            "reason": f"intimacy_score={final_score:.2f}",
            "extra": {
                "rule": rule_score,
                "local": local_score,
                "third": third_score,
                "source": "computed"
            }
        }
        
        # 步骤 4: 存入向量库
        if self.vector_store:
            await self._store_sample(text, context, result)
        
        return result
    
    async def _third_party_score(
        self, 
        text: str, 
        context: Dict[str, Any]
    ) -> Optional[float]:
        """调用第三方 API 获取评分"""
        if not self.third_party_adapter:
            return None
        
        try:
            # 通过适配器调用第三方平台
            return await self.third_party_adapter.get_intimacy_score(text, context)
        except Exception as e:
            # 记录错误但不中断流程
            logger.error(f"Third party API failed: {e}")
            return None
```

### 2.1 ThirdPartyAdapter 接口（依赖注入）

第三方平台适配器接口，由服务端程序实现：

```python
class ThirdPartyAdapter(ABC):
    """第三方平台适配器接口"""
    
    @abstractmethod
    async def get_intimacy_score(
        self, 
        text: str, 
        context: Dict[str, Any]
    ) -> float:
        """
        调用第三方平台获取亲密度评分
        
        Args:
            text: 待审核文本
            context: 上下文信息
            
        Returns:
            0~1 之间的亲密度评分
            
        Raises:
            ThirdPartyAPIError: 当 API 调用失败时
        """
        pass
```

**库模式使用示例**：

```python
# 服务端程序实现适配器
class MyThirdPartyAdapter(ThirdPartyAdapter):
    def __init__(self, api_client):
        self.api_client = api_client  # 服务端已有的 API 客户端
    
    async def get_intimacy_score(self, text: str, context: Dict[str, Any]) -> float:
        # 调用服务端已集成的第三方平台
        response = await self.api_client.analyze_intimacy(text, context)
        return response.score

# 初始化审核服务
adapter = MyThirdPartyAdapter(my_api_client)
intimacy_checker = IntimacyChecker(
    threshold=0.6,
    vector_store=vector_store,
    cache=cache,
    third_party_adapter=adapter  # 注入实现
)

# 使用
result = await intimacy_checker.check("你好", {"profile": {...}})
```

**服务模式使用示例**：

```python
# 微服务内部实现适配器
class OpenAIAdapter(ThirdPartyAdapter):
    def __init__(self, api_key: str):
        self.client = OpenAI(api_key=api_key)
    
    async def get_intimacy_score(self, text: str, context: Dict[str, Any]) -> float:
        # 直接调用 OpenAI API
        response = await self.client.chat.completions.create(
            model="gpt-4",
            messages=[{"role": "user", "content": f"Rate intimacy: {text}"}]
        )
        return parse_score(response)

# FastAPI 路由中使用
adapter = OpenAIAdapter(settings.OPENAI_API_KEY)
intimacy_checker = IntimacyChecker(third_party_adapter=adapter)
```

### 3. VectorStore 接口

向量数据库的抽象接口，支持 Qdrant、Milvus、pgvector 等多种实现：

```python
class VectorStore(ABC):
    """向量数据库抽象接口"""
    
    @abstractmethod
    async def search(
        self,
        query_embedding: List[float],
        top_k: int = 10,
        filters: Dict[str, Any] = None
    ) -> List[Dict[str, Any]]:
        """
        向量相似度搜索
        
        Args:
            query_embedding: 查询向量
            top_k: 返回前 k 个结果
            filters: 元数据过滤条件
            
        Returns:
            相似样本列表，每个包含 similarity、text、profile、result 等字段
        """
        pass
    
    @abstractmethod
    async def insert(
        self,
        embedding: List[float],
        metadata: Dict[str, Any]
    ) -> str:
        """
        插入新向量
        
        Args:
            embedding: 向量
            metadata: 元数据（文本、画像、审核结果等）
            
        Returns:
            向量 ID
        """
        pass
```

### 4. ProfileSummaryBuilder

用户画像摘要生成器，支持版本化模板：

```python
class ProfileSummaryBuilder:
    """用户画像摘要生成器"""
    
    # 版本化模板
    TEMPLATES = {
        "v1.0": """
年龄:{age}
性别:{gender}
人设:{persona}
亲密阶段:{intimacy_stage}
""",
        "v2.0": """
年龄:{age}
性别:{gender}
人设:{persona}
亲密阶段:{intimacy_stage}
沟通风格:{chat_style}
依恋类型:{attachment}
"""
    }
    
    def build(
        self, 
        raw_profile: Dict[str, Any], 
        profile_version: str
    ) -> str:
        """
        根据版本生成用户画像摘要
        
        Args:
            raw_profile: 原始画像 JSON
            profile_version: 画像版本号
            
        Returns:
            自然语言摘要
        """
        template = self.TEMPLATES.get(profile_version)
        if not template:
            raise ValueError(f"Unknown profile_version: {profile_version}")
        
        # 安全获取字段值
        values = {
            k: self._safe_get(raw_profile, k) 
            for k in self._extract_fields(template)
        }
        
        return template.format(**values).strip()
    
    def _safe_get(self, profile: dict, key: str) -> str:
        """安全获取字段，缺失时返回'未知'"""
        v = profile.get(key)
        if v is None:
            return "未知"
        if isinstance(v, list):
            return ",".join(map(str, v))
        return str(v)
```

### 5. EmbeddingManager

Embedding 生成与版本管理：

```python
class EmbeddingManager:
    """Embedding 生成与版本管理"""
    
    def __init__(
        self,
        embed_fn: Callable,
        active_version: str,
        profile_builder: ProfileSummaryBuilder
    ):
        self.embed_fn = embed_fn
        self.active_version = active_version
        self.profile_builder = profile_builder
    
    async def generate_joint_embedding(
        self,
        text: str,
        raw_profile: Dict[str, Any],
        profile_version: str
    ) -> Dict[str, Any]:
        """
        生成文本 + 用户画像的联合 embedding
        
        Args:
            text: 文本内容
            raw_profile: 用户画像
            profile_version: 画像版本
            
        Returns:
            {
                "embedding": List[float],
                "embedding_version": str,
                "profile_version": str,
                "profile_summary": str
            }
        """
        # 生成画像摘要
        profile_summary = self.profile_builder.build(
            raw_profile, 
            profile_version
        )
        
        # 拼接输入
        joint_input = f"""
句子: {text}
用户画像描述:
{profile_summary}
"""
        
        # 生成 embedding
        embedding = await self.embed_fn(joint_input)
        
        return {
            "embedding": embedding,
            "embedding_version": self.active_version,
            "profile_version": profile_version,
            "profile_summary": profile_summary
        }
```

### 6. CacheLayer

Redis 缓存层实现：

```python
class CacheLayer:
    """Redis 缓存层"""
    
    def __init__(self, redis_url: str = "redis://localhost:6379/0"):
        self.client = redis.Redis.from_url(redis_url)
    
    def make_key(self, model: str, text: str) -> str:
        """生成缓存 key"""
        norm = text.strip().lower()
        raw = f"{model}:{norm}"
        return hashlib.sha256(raw.encode()).hexdigest()
    
    async def get(self, key: str) -> Optional[Dict]:
        """获取缓存"""
        val = self.client.get(key)
        if val:
            return json.loads(val)
        return None
    
    async def set(
        self, 
        key: str, 
        value: Dict, 
        ttl: int = 604800  # 7 天
    ):
        """设置缓存"""
        self.client.setex(key, ttl, json.dumps(value))
```

### 7. PolicyEngine

策略引擎实现：

```python
class PolicyEngine:
    """策略引擎"""
    
    def __init__(self, policy_name: str = "default"):
        self.policy_name = policy_name
    
    def decide(self, results: Dict[str, Dict]) -> Dict[str, Any]:
        """
        根据所有审核结果做出最终决策
        
        Args:
            results: {plugin_name: plugin_result}
            
        Returns:
            {
                "final": "pass" | "warn" | "rewrite" | "reject",
                "by": str,  # 触发决策的插件名称
                "details": dict
            }
        """
        # 优先级：reject > rewrite > warn > pass
        for name, res in results.items():
            if res["label"] == "reject":
                return {
                    "final": "reject",
                    "by": name,
                    "details": res
                }
        
        for name, res in results.items():
            if res["label"] == "rewrite":
                return {
                    "final": "rewrite",
                    "by": name,
                    "details": res
                }
        
        for name, res in results.items():
            if res["label"] == "warn":
                return {
                    "final": "warn",
                    "by": name,
                    "details": res
                }
        
        return {
            "final": "pass",
            "by": None,
            "details": {}
        }
```

### 8. PipelineExecutor

管道执行器实现：

```python
class PipelineExecutor:
    """管道执行器"""
    
    async def run(
        self,
        text: str,
        context: Dict[str, Any],
        plugins: List[ModerationPlugin],
        policy_engine: PolicyEngine
    ) -> Tuple[Dict, Dict]:
        """
        执行审核管道
        
        Args:
            text: 待审核文本
            context: 上下文
            plugins: 审核插件列表
            policy_engine: 策略引擎
            
        Returns:
            (decision, results)
        """
        results = {}
        
        # 串行执行所有插件
        for plugin in plugins:
            result = await plugin.check(text, context)
            results[plugin.name] = result
        
        # 策略决策
        decision = policy_engine.decide(results)
        
        return decision, results
```

## 数据模型

### 1. 审核样本表（PostgreSQL）

```sql
CREATE TABLE intimacy_samples (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    -- 输入
    text TEXT NOT NULL,
    profile_version VARCHAR(16) NOT NULL,
    raw_profile JSONB NOT NULL,
    profile_summary TEXT NOT NULL,
    
    -- 输出
    intimacy_score FLOAT NOT NULL,
    label VARCHAR(16) NOT NULL,
    confidence FLOAT,
    
    -- 元数据
    embedding_model VARCHAR(64) NOT NULL,
    embedding_version VARCHAR(32) NOT NULL,
    model_provider VARCHAR(32),
    model_version VARCHAR(64),
    source VARCHAR(32) NOT NULL,  -- retrieval | third_party | local_model | rule
    
    -- 时间戳
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- 索引
    INDEX idx_profile_version (profile_version),
    INDEX idx_embedding_version (embedding_version),
    INDEX idx_created_at (created_at)
);
```

### 2. 向量数据库 Schema（Qdrant）

```python
# Collection 配置
collection_config = {
    "name": "intimacy_emb_v2025_01",
    "vectors": {
        "size": 1536,  # text-embedding-3-large
        "distance": "Cosine"
    },
    "payload_schema": {
        "text": "keyword",
        "profile_version": "keyword",
        "intimacy_stage": "integer",
        "intimacy_score": "float",
        "label": "keyword",
        "embedding_version": "keyword",
        "sample_id": "keyword"  # 关联 PostgreSQL
    }
}
```

### 3. API 请求/响应模型

```python
from pydantic import BaseModel
from typing import List, Dict, Any, Optional

class ModerationRequest(BaseModel):
    text: str
    dimensions: List[str] = ["intimacy"]
    context: Optional[Dict[str, Any]] = None
    policy: Optional[str] = "default"

class ModerationResponse(BaseModel):
    decision: Dict[str, Any]
    results: Dict[str, Any]
    metadata: Dict[str, Any]  # 包含检索命中率、耗时等
```


## 正确性属性

*属性（Property）是一种特征或行为，应该在系统的所有有效执行中保持为真——本质上是关于系统应该做什么的形式化陈述。属性是人类可读规范和机器可验证正确性保证之间的桥梁。*

### 属性 1：插件结果格式一致性

*对于任何* 实现了 ModerationPlugin 接口的插件和任意输入，调用 check 方法返回的结果必须包含 score、label、reason 和 extra 四个字段，且 score 在 0 到 1 之间，label 为 pass、warn、rewrite 或 reject 之一。

**验证需求：1.3**

### 属性 2：亲密度评分范围约束

*对于任何* 文本和用户画像输入，Intimacy_Checker 返回的 score 字段必须在 0 到 1 之间（包含边界值）。

**验证需求：2.2**

### 属性 3：评分到标签的确定性映射

*对于任何* 给定的评分和阈值配置，相同的评分必须始终映射到相同的标签（pass、warn、rewrite 或 reject）。

**验证需求：2.3**

### 属性 4：向量检索优先性

*对于任何* 审核请求，如果向量库中存在相似度高于阈值（如 0.95）的历史样本，系统必须复用该样本的结果而不调用审核模型。

**验证需求：3.4, 3.6**

### 属性 5：样本存储完整性

*对于任何* 通过审核模型计算得到的新结果，系统必须将文本、用户画像、embedding 和审核结果完整存入向量库和数据库。

**验证需求：3.2, 3.7**

### 属性 6：联合 Embedding 生成

*对于任何* 文本和用户画像，生成的 embedding 必须基于文本和 Profile_Summary 的拼接输入，而不是单独的文本或画像。

**验证需求：4.3, 4.5**

### 属性 7：Profile Summary 字段完整性

*对于任何* 用户画像，生成的 Profile_Summary 必须包含该画像版本模板中定义的所有关键字段（年龄、性别、人设、亲密阶段等）。

**验证需求：4.2**

### 属性 8：画像版本向后兼容性

*对于任何* 老版本的用户画像样本，系统必须能够正确解析和处理，即使该样本缺少新版本中定义的字段。

**验证需求：5.7**

### 属性 9：Embedding 版本隔离

*对于任何* 向量检索请求，系统必须只在与查询 embedding 相同版本的向量集合中进行搜索，禁止跨版本混合检索。

**验证需求：6.3**

### 属性 10：缓存键一致性

*对于任何* 相同的文本和模型版本组合，Cache_Layer 必须生成相同的缓存键，确保缓存能够被正确命中。

**验证需求：7.3**

### 属性 11：缓存优先级

*对于任何* 第三方 API 调用请求，系统必须先检查缓存，只有在缓存未命中时才实际调用第三方 API。

**验证需求：7.2, 7.4**

### 属性 12：缓存写入完整性

*对于任何* 第三方 API 调用成功返回的结果，系统必须将结果写入缓存并设置 TTL。

**验证需求：7.5, 7.6**

### 属性 13：策略决策优先级

*对于任何* 审核插件结果集合，Policy_Engine 的决策必须遵循优先级：reject > rewrite > warn > pass，即如果任一插件返回 reject，最终决策必须为 reject。

**验证需求：8.3, 8.4, 8.5**

### 属性 14：决策溯源完整性

*对于任何* 非 pass 的最终决策，系统必须在决策结果中标注触发该决策的审核维度名称。

**验证需求：8.6**

### 属性 15：API 响应格式一致性

*对于任何* 有效的审核请求，API 响应必须包含 decision 和 results 两个顶层字段，其中 results 包含所有启用的审核维度的详细结果。

**验证需求：9.3, 9.6, 9.7**

### 属性 16：元数据记录完整性

*对于任何* 审核样本，系统必须记录 source 字段（标识结果来源）和 confidence 字段（标识置信度），以及 embedding_model、embedding_version 和 profile_version。

**验证需求：3.5, 6.1, 10.5, 10.6**

## 错误处理

### 1. 向量库不可用

当向量库不可用时，系统应：
- 跳过向量检索步骤
- 直接使用规则引擎或模型进行审核
- 记录错误日志
- 继续提供审核服务（降级模式）

### 2. 缓存不可用

当 Redis 缓存不可用时，系统应：
- 跳过缓存查询和写入
- 直接调用第三方 API
- 记录错误日志
- 不影响核心审核功能

### 3. 第三方 API 失败

当第三方 API 调用失败时，系统应：
- 回退到规则引擎评分
- 如果配置了本地模型，使用本地模型
- 标记结果的 confidence 为较低值
- 记录失败原因和重试次数

### 4. 用户画像版本不匹配

当遇到未知的 profile_version 时，系统应：
- 使用最新版本的模板尝试解析
- 对缺失字段使用默认值"未知"
- 记录警告日志
- 继续处理请求

### 5. Embedding 生成失败

当 embedding 生成失败时，系统应：
- 跳过向量检索
- 使用规则引擎或第三方 API
- 不存储该样本到向量库
- 记录错误详情

## 测试策略

### 单元测试

单元测试用于验证特定组件的行为和边界条件：

1. **插件接口测试**
   - 测试 ModerationPlugin 接口的实现
   - 验证返回格式的正确性
   - 测试边界条件（空文本、特殊字符等）

2. **评分融合逻辑测试**
   - 测试多个评分来源的融合算法
   - 验证权重配置的影响
   - 测试单一来源和多来源场景

3. **缓存键生成测试**
   - 测试相同输入生成相同键
   - 测试不同输入生成不同键
   - 测试特殊字符处理

4. **策略引擎决策测试**
   - 测试各种结果组合的决策逻辑
   - 验证优先级规则
   - 测试边界情况

### 属性测试

属性测试用于验证系统在大量随机输入下的通用规则：

1. **属性 1-16 的实现**
   - 每个属性对应一个属性测试
   - 使用属性测试框架（如 Hypothesis）
   - 最少 100 次迭代

2. **测试标签格式**
   ```python
   # Feature: moderation-service, Property 1: 插件结果格式一致性
   @given(text=st.text(), profile=st.dictionaries(...))
   def test_plugin_result_format(text, profile):
       result = plugin.check(text, {"profile": profile})
       assert "score" in result
       assert "label" in result
       assert "reason" in result
       assert "extra" in result
       assert 0 <= result["score"] <= 1
       assert result["label"] in ["pass", "warn", "rewrite", "reject"]
   ```

3. **向量检索复用测试**
   ```python
   # Feature: moderation-service, Property 4: 向量检索优先性
   @given(text=st.text(), profile=st.dictionaries(...))
   def test_vector_retrieval_priority(text, profile):
       # 先存入一个高相似度样本
       service.store_sample(text, profile, mock_result)
       
       # 再次请求相同内容
       result = service.check(text, profile)
       
       # 验证结果来自检索而非计算
       assert result["extra"]["source"] == "retrieval"
   ```

### 集成测试

集成测试验证组件间的协作：

1. **端到端审核流程**
   - 测试完整的请求-响应流程
   - 验证向量检索、缓存、模型调用的协作
   - 测试多维度审核的协同工作

2. **数据库集成**
   - 测试 PostgreSQL 和 Qdrant 的数据一致性
   - 验证事务处理
   - 测试并发写入

3. **第三方 API 集成**
   - 使用 mock 服务测试 API 调用
   - 验证错误处理和重试逻辑
   - 测试超时和限流场景

### 性能测试

1. **向量检索性能**
   - 测试不同数据量下的检索延迟
   - 验证 top_k 参数的影响
   - 测试并发检索能力

2. **缓存命中率**
   - 监控缓存命中率指标
   - 测试不同 TTL 配置的影响
   - 验证缓存容量管理

3. **端到端延迟**
   - 测试 P50、P95、P99 延迟
   - 区分检索命中和未命中场景
   - 测试不同审核维度组合的性能

