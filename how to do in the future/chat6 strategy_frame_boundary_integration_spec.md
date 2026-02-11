# Strategy–Frame–Boundary Integration Spec

本规范补全三项关键能力：
1) Strategy × Stage × Interaction Frame 合法性矩阵
2) Interaction Frame 写入 Embedding / Vector Retrieval 的工程规范
3) Recovery / Negative 的状态机（FSM）设计

目标：让 **策略生成、关系边界、向量复用、LLM 审核** 完全解耦，但协同工作。

---

## 1. Strategy × Stage × Interaction Frame 合法性矩阵

### 1.1 Stage 定义回顾

| Stage | 含义 |
|------|------|
| 1 | stranger |
| 2 | acquaintance |
| 3 | friend |
| 4 | intimate |
| 5 | bonded |

---

### 1.2 Frame 合法性矩阵（核心决策表）

> 含义：在该 stage 下，**使用该 frame 是否天然安全**

| Stage \ Frame | Safe (S) | Marginal (M) | Risky (R) |
|--------------|----------|--------------|-----------|
| 1 stranger | ✅ | ⚠️（需审查） | ❌ |
| 2 acquaintance | ✅ | ⚠️ | ❌ |
| 3 friend | ✅ | ✅ | ⚠️ |
| 4 intimate | ✅ | ✅ | ⚠️ / ✅（部分） |
| 5 bonded | ✅ | ✅ | ✅ |

说明：
- ❌ = 不允许，必须降级或进入 Recovery
- ⚠️ = 允许，但必须经过 LLM / embedding double check
- ✅ = 可直接放行（可跳过 LLM）

---

### 1.3 Strategy → Frame → 决策路径

```text
Strategy
 ↓
Base Frame (S/M/R)
 ↓
Stage Matrix
 ↓
Decision:
- allow
- allow_with_check
- downgrade
- block
```

---

## 2. Interaction Frame × Embedding 集成规范

### 2.1 向量存储 Schema（强制）

```json
{
  "id": "uuid",
  "text": "candidate reply",
  "embedding": [ ... ],
  "metadata": {
    "interaction_frame": "S | M | R",
    "strategy_category": "Safe | Balanced | Risky | Recovery | Negative",
    "stage": 3,
    "language": "en",
    "dialogue_risk": "low | medium | high",
    "recovery_state": false
  }
}
```

---

### 2.2 向量检索优先级规则

```text
priority order:
1. same interaction_frame
2. same stage (±1)
3. same language
4. same strategy_category
```

用途：
- 高置信度历史判定复用
- 快速跳过 LLM
- 降低 token 消耗

---

### 2.3 Frame-aware Retrieval 示例

```python
results = vector_store.search(
    query_embedding,
    filter={
        "interaction_frame": current_frame,
        "stage": {"$gte": stage-1, "$lte": stage+1}
    },
    top_k=5
)
```

---

## 3. Recovery / Negative 状态机（FSM）设计

### 3.1 状态定义

```text
NORMAL        正常互动
RECOVERY      主动修复 / 降压
MISALIGNED    自我价值下探（Negative）
EXIT          安全退出
```

---

### 3.2 状态转移图（文字版）

```text
NORMAL
 ├─(boundary_warning)──▶ RECOVERY
 ├─(neediness_signal)──▶ MISALIGNED
 └─(severe_violation)──▶ EXIT

RECOVERY
 ├─(stabilized)────────▶ NORMAL
 ├─(repeat_violation)──▶ EXIT

MISALIGNED
 ├─(self_reset)────────▶ RECOVERY
 └─(persistence)───────▶ EXIT
```

---

### 3.3 FSM 驱动规则

```python
def next_state(current_state, signals):
    if current_state == "NORMAL":
        if "boundary_warning" in signals:
            return "RECOVERY"
        if "neediness_signal" in signals:
            return "MISALIGNED"

    if current_state == "RECOVERY":
        if "stabilized" in signals:
            return "NORMAL"
        if "repeat_violation" in signals:
            return "EXIT"

    if current_state == "MISALIGNED":
        if "self_reset" in signals:
            return "RECOVERY"
        return "EXIT"

    return current_state
```

---

### 3.4 FSM 对 Frame 的强制影响

```text
RECOVERY  → interaction_frame 上限 = S
MISALIGNED → interaction_frame = S + 强制 Safe / Recovery 策略
EXIT → 不生成回复
```

---

## 4. 全链路整合视图（最终形态）

```text
Dialogue Context
 ↓
Strategy Generator
 ↓
Strategy Category
 ↓
Interaction Frame (IR)
 ↓
FSM State Gate
 ↓
Stage × Frame Matrix
 ↓
Embedding Retrieval
 ↓
LLM Boundary Check (if needed)
 ↓
Final Reply / Repair / Exit
```

---

## 5. 设计原则（不可破坏）

1. Strategy ≠ Frame（永远解耦）
2. Frame 是系统级中间表示（IR）
3. FSM 优先级高于 LLM
4. Embedding 只能在同 Frame 空间内对比
5. 所有越界都必须可回溯（strategy + frame + state）

---

> 这套结构的本质是：
> **Relationship Control Plane（关系控制平面）**
> LLM 只是其中一个执行器

