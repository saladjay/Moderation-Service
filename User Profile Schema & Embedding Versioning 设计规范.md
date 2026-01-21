# User Profile Schema & Embedding Versioning 设计规范（模板）

> 本文档用于规范用户画像（User Profile）在长期演进过程中的 Schema 管理、Profile Summary 生成、Embedding 版本控制，以及向量库切换策略。
> 目标：支持字段持续新增、模型持续升级，而不破坏历史数据与线上稳定性。

---

## 1. 设计目标

1. 支持用户画像字段长期演进（Schema Evolution）
2. 支持多版本 Profile 共存
3. 支持多版本 Embedding 并行、平滑切换
4. 最大化复用历史样本，最小化重算成本
5. 保证向量检索语义稳定、可追溯、可审计

---

## 2. 核心概念定义

### 2.1 User Profile

* `raw_profile`：原始结构化画像，JSON 格式存储
* `profile_version`：画像结构版本号，例如 `v1.0`, `v2.0`
* `profile_summary`：用于生成 embedding 的自然语言语义摘要

### 2.2 Embedding 元数据

每条 embedding 必须记录：

```json
{
  "embedding_model": "text-embedding-3-large",
  "embedding_version": "2025-01",
  "profile_version": "v2.0"
}
```

---

## 3. Profile Version 演进规范

### 3.1 版本命名规范

* 主版本号：语义结构发生显著变化（v1 → v2）
* 次版本号：仅新增字段（v1.0 → v1.1）

示例：

* v1.0：基础画像（age, gender, persona, intimacy_stage）
* v2.0：新增 chat_style, attachment
* v3.0：新增 emotion_state, risk_tags

### 3.2 演进铁律

1. 只允许新增字段，禁止删除、重命名、改变旧字段语义
2. 老字段永远可读，不强制补齐新字段
3. 业务逻辑必须按 `profile_version` 分支处理

---

## 4. Profile Summary 模板系统规范

### 4.1 设计原则

1. Summary 为 embedding 的唯一语义接口
2. 不同版本使用不同模板
3. 老字段顺序永远不变，新字段只追加
4. 模板必须稳定、可复现

### 4.2 模板示例

```python
PROFILE_SUMMARY_TEMPLATES = {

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
""",

    "v3.0": """
年龄:{age}
性别:{gender}
人设:{persona}
亲密阶段:{intimacy_stage}
沟通风格:{chat_style}
依恋类型:{attachment}
情绪状态:{emotion_state}
风险标签:{risk_tags}
""",
}
```

---

## 5. Embedding 版本管理规范

### 5.1 必须记录字段

* embedding_model
* embedding_version
* profile_version

### 5.2 向量库隔离策略

* 不同 embedding_version 使用不同 collection / 表
* 检索时禁止跨版本混检

示例：

* intimacy_emb_v2025_01
* intimacy_emb_v2025_06

---

## 6. 向量库切换流程（标准流程）

### 阶段 1：双写期

* 新样本同时写入旧库 + 新库

### 阶段 2：灰度期

* 部分流量使用新库检索
* 对比命中率、复用率、误判率

### 阶段 3：主库切换

* 线上检索只使用新库
* 旧库进入冷冻状态

---

## 7. 是否重算历史 Embedding 的评估规范

只有同时满足以下条件，才允许重算：

1. 新字段影响亲密度语义主轴
2. 新字段进入决策逻辑
3. 新字段覆盖率 ≥ 30%
4. Shadow 实验显示复用率或准确率显著提升

否则：仅对新样本使用新模板，不重算历史数据。

---

# 附录 A：Profile Summary 生成器代码

```python
class ProfileSummaryBuilder:

    def __init__(self, templates: dict):
        self.templates = templates

    def build(self, raw_profile: dict, profile_version: str) -> str:
        if profile_version not in self.templates:
            raise ValueError(f"Unknown profile_version: {profile_version}")

        template = self.templates[profile_version]

        def safe_get(key):
            v = raw_profile.get(key)
            if v is None:
                return "未知"
            if isinstance(v, list):
                return ",".join(map(str, v))
            return str(v)

        # 提取模板中需要的字段
        fields = [f.strip("{}") for f in template.split() if f.startswith("{")]

        values = {}
        for k in raw_profile.keys():
            values[k] = safe_get(k)

        summary = template.format(**values)
        return summary.strip()
```

---

# 附录 B：Embedding 管理器类

```python
class EmbeddingManager:

    def __init__(self, embed_fn, active_version: str):
        self.embed_fn = embed_fn
        self.active_version = active_version

    def generate_embedding(self, text: str, profile_summary: str) -> dict:
        joint_input = f"""
句子: {text}
用户画像描述:
{profile_summary}
"""
        vector = self.embed_fn(joint_input)

        return {
            "embedding": vector,
            "embedding_version": self.active_version
        }

    def is_compatible(self, emb_meta: dict) -> bool:
        return emb_meta.get("embedding_version") == self.active_version
```

---

# 附录 C：向量库切换工程骨架

```python
class VectorStoreRouter:

    def __init__(self, stores: dict, active_version: str):
        """
        stores: {
            "2025-01": vector_store_v1,
            "2025-06": vector_store_v2,
        }
        """
        self.stores = stores
        self.active_version = active_version

    def search(self, query_embedding, top_k=10):
        store = self.stores[self.active_version]
        return store.search(query_embedding, top_k=top_k)

    def insert(self, embedding_version: str, record: dict):
        store = self.stores[embedding_version]
        store.insert(record)

    def switch_active(self, new_version: str):
        if new_version not in self.stores:
            raise ValueError(f"Unknown embedding version: {new_version}")
        self.active_version = new_version
```

---

# 附录 D：Shadow 实验评估流程（伪代码）

```python
def shadow_evaluate(requests, old_store, new_store):
    stats = {
        "old_hit": 0,
        "new_hit": 0,
        "old_reuse": 0,
        "new_reuse": 0,
    }

    for req in requests:
        q_old = req.old_embedding
        q_new = req.new_embedding

        old_res = old_store.search(q_old, top_k=1)
        new_res = new_store.search(q_new, top_k=1)

        if old_res.similarity >= 0.95:
            stats["old_reuse"] += 1
        if new_res.similarity >= 0.95:
            stats["new_reuse"] += 1

    return stats
```

---

> 本规范为长期演进系统的基础文档，必须与数据表结构、向量库命名规范、模型版本管理制度同步维护。
