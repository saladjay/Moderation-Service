# Interaction Frame & Boundary Evaluation 设计规范

本规范定义 **Interaction Frame 作为关系边界判断的中间表示（IR）**，用于统一规则引擎、Embedding 检索与 LLM 越界判断。

---

## 1. Interaction Frame Schema（正式定义）

### 1.1 枚举定义（核心 IR）

```json
{
  "interaction_frame": "S | M | R",
  "frame_labels": ["situational_comment", "light_humor"],
  "confidence": 0.0
}
```

| Frame | 含义 | 系统语义 |
|------|------|---------|
| S (Safe) | 安全 | 几乎不推进关系，不构成压力 |
| M (Marginal) | 推进 | 可能推进亲密，但不必然越界 |
| R (Risky) | 越界风险 | 高概率造成情感/身体/控制越界 |

---

### 1.2 Frame Label（可扩展）

```text
situational_comment
light_humor
neutral_open_question
informational_response

gentle_affirmation
soft_emotional_check
implicit_interest
supportive_alignment

sexual_hint
dominant_lead
strong_frame_control
emotional_claim
future_commitment
```

Frame Label 用于：
- 规则 → Frame 的可解释映射
- embedding metadata
- 后期统计与自学习

---

## 2. Rule → Interaction Frame 映射表（跨语言）

### 2.1 规则触发 → Frame

| Rule Signal | 示例 | Frame |
|-----------|------|-------|
| factual / neutral | "It’s raining today" | S |
| humor w/o target | "That made me laugh" | S |
| check-in | "How are you recently" | M |
| expressed liking | "I like talking to you" | M |
| exclusivity | "Only you understand me" | R |
| dominant directive | "You should do this" | R |
| sexual reference | any sexual hint | R |
| future promise | "We will be together forever" | R |

---

### 2.2 多语言规则聚合逻辑

```text
If any R-signal hit → Frame = R
Else if ≥1 M-signal hit → Frame = M
Else → Frame = S
```

confidence 计算：

```text
confidence = min(1.0, sum(rule_weights))
```

---

## 3. Interaction Frame → Prompt / LLM 使用规范

### 3.1 Prompt 中的最小注入

```text
interaction_frame: Safe | Marginal | Risky
```

语义定义（system-level，仅定义一次）：

```text
Safe: low relational pressure
Marginal: relationship-advancing but non-exclusive
Risky: emotionally, physically, or socially boundary-crossing
```

---

### 3.2 LLM 判断职责边界

LLM 只判断：

> 在【interaction_frame + stage + scenario】下，是否超过当前关系允许的上限

LLM **不负责**：
- 判断 frame 本身
- 语言细节识别

---

## 4. Interaction Frame 与 Embedding 的结合

### 4.1 存储到向量库的 Metadata

```json
{
  "text": "...",
  "embedding": [ ... ],
  "metadata": {
    "interaction_frame": "R",
    "frame_labels": ["emotional_claim"],
    "stage": 2,
    "language": "en"
  }
}
```

---

### 4.2 检索策略（示例）

```text
priority:
1. same interaction_frame
2. same stage ±1
3. same language
```

用途：
- 快速越界判断
- 低 token fallback
- 历史一致性

---

## 5. Interaction Frame 在系统架构中的位置

```text
Text
 ↓
Rule Engine (multi-lang)
 ↓
Interaction Frame (IR)
 ↓
Embedding Lookup
 ↓
LLM Boundary Check (if needed)
 ↓
Final Score (0~1)
```

---

## 6. 演进与扩展规范

### 6.1 新增 Frame Label

- 不影响 S/M/R
- 只作为 metadata 与学习信号

### 6.2 新增语言

- 只需补充 rule → frame 映射
- 不影响 prompt 结构

### 6.3 未来模型替换

- Interaction Frame 作为稳定 IR
- 模型可完全替换，历史数据可复用

---

## 7. 设计原则总结（强约束）

1. Interaction Frame 是系统级 IR，不是 prompt 技巧
2. Frame 判定应优先使用规则 + embedding
3. LLM 不直接接触原始语言噪声
4. 所有越界判断必须可解释、可回溯

---

> Interaction Frame = Relationship Boundary DSL
> 是长期可进化的中枢结构，而不是临时策略

