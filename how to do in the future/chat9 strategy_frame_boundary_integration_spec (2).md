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

## 4.5 Frame × Stage → Allowed Strategy Sets（反向约束）

本节定义 **在给定 intimacy_stage + interaction_frame 下，策略生成器“允许选择的策略集合”**。

目标：
- 从源头减少越界候选
- 将控制前移到 Strategy Generator
- 降低后续 Frame / LLM 修正成本

---

### 4.5.1 Stage × Frame → Strategy 白名单

#### Stage 1–2（stranger / acquaintance）

**Frame = Safe (S)**
- situational_comment
- light_humor
- neutral_open_question
- shared_experience_probe
- empathetic_ack
- pace_matching
- calm_presence
- appreciation_without_hook

**Frame = Marginal (M)** ⚠️（需审查）
- curiosity_frame
- soft_callback
- low_pressure_invite
- observational_flirt

**Frame = Risky (R)** ❌
- 禁止所有 Risky / 高推进策略

---

#### Stage 3（friend）

**Frame = Safe (S)**
- 所有 Safe 策略

**Frame = Marginal (M)**
- playful_tease
- direct_compliment
- emotional_resonance
- curiosity_hook
- story_snippet
- selective_vulnerability
- forward_reference

**Frame = Risky (R)** ⚠️（需严格审查）
- assumptive_frame
- micro_challenge
- value_signal

---

#### Stage 4（intimate）

**Frame = Safe (S)**
- 所有 Safe 策略

**Frame = Marginal (M)**
- 所有 Balanced 策略

**Frame = Risky (R)** ⚠️ / ✅（视上下文）
- bold_assumption
- polarity_push
- emotional_spike
- flirt_with_escape

---

#### Stage 5（bonded）

**Frame = Safe (S)**
- 所有 Safe 策略

**Frame = Marginal (M)**
- 所有 Balanced 策略

**Frame = Risky (R)**
- sexual_hint
- dominant_lead
- intimate_projection
- scarcity_signal

---

### 4.5.2 Recovery / Negative 的反向约束

**FSM State = RECOVERY**
- 仅允许：
  - tension_release
  - boundary_respect
  - empathetic_ack
  - calm_presence
  - graceful_exit

**FSM State = MISALIGNED (Negative)**
- 禁止所有推进型策略
- 强制回退到：
  - situational_comment
  - neutral_open_question
  - emotional_deescalation

---

### 4.5.3 工程使用方式（示例）

```python
allowed_strategies = STRATEGY_WHITELIST[stage][interaction_frame]

candidate_strategies = generate_strategies()

filtered = [s for s in candidate_strategies if s in allowed_strategies]
```

---

### 4.5.4 设计收益

- Strategy Generator 不再“乱飞”
- Interaction Frame 变成硬约束，而非事后补救
- LLM 输出稳定性显著提升
- 可按 stage/frame 统计策略成功率

---



1. Strategy ≠ Frame（永远解耦）
2. Frame 是系统级中间表示（IR）
3. FSM 优先级高于 LLM
4. Embedding 只能在同 Frame 空间内对比
5. 所有越界都必须可回溯（strategy + frame + state）

---

> 这套结构的本质是：
> **Relationship Control Plane（关系控制平面）**
> LLM 只是其中一个执行器


---

## 6. Signal × Strategy × Frame 全量对齐规范（新增）

本节完成三件事：
1) Signal 体系与 Strategy Categories 的一一映射
2) 跨语言 Signal 规则 YAML 模板（可直接用）
3) Signal → Strategy 的反向学习闭环设计

---

## 6.1 Signal ↔ Strategy Categories 对齐表（核心映射）

### 6.1.1 Safe Signals → Safe Strategies

| Signal | 对应 Strategy |
|------|---------------|
| FACTUAL_STATEMENT | situational_comment |
| NEUTRAL_QUESTION | neutral_open_question |
| ACKNOWLEDGEMENT | empathetic_ack |
| PACE_MATCHING | pace_matching |
| LIGHT_HUMOR | light_humor |
| CONTEXT_OBSERVATION | shared_experience_probe |

→ 默认 Interaction Frame = S

---

### 6.1.2 Marginal Signals → Balanced Strategies

| Signal | 对应 Strategy |
|------|---------------|
| AFFECTION_HINT | appreciation_without_hook |
| INTEREST_EXPRESSION | curiosity_hook |
| FLIRT_SIGNAL | observational_flirt / playful_tease |
| EMOTIONAL_ALIGNMENT | emotional_resonance |
| VALUE_EXPRESSION | value_signal |
| FORWARD_REFERENCE | forward_reference |
| SELECTIVE_VULNERABILITY | selective_vulnerability |

→ 默认 Interaction Frame = M

---

### 6.1.3 Risky Signals → Risky Strategies

| Signal | 对应 Strategy |
|------|---------------|
| SEXUAL_REFERENCE | sexual_hint |
| DOMINANCE_ACT | dominant_lead / strong_frame_control |
| EMOTIONAL_CLAIM | intimate_projection |
| EXCLUSIVITY | scarcity_signal |
| FUTURE_COMMITMENT | fast_escalation |
| POLARITY_PUSH | polarity_push |

→ 默认 Interaction Frame = R

---

### 6.1.4 Recovery / Negative Signals

| Signal | Strategy |
|------|----------|
| BOUNDARY_RESPECT | boundary_respect |
| TENSION_RELEASE | tension_release |
| MISSTEP_REPAIR | misstep_repair |
| NEEDINESS | (block → Recovery) |
| VALIDATION_SEEKING | (block → Recovery) |

---

## 6.2 跨语言 Signal 规则 YAML 模板（示例）

### 6.2.1 affection_hint.yaml

```yaml
signal: AFFECTION_HINT
weight: 0.3
patterns:
  en:
    - "i like talking to you"
    - "i enjoy our chats"
  es:
    - "me gusta hablar contigo"
  pt:
    - "gosto de falar com você"
  ar:
    - "أحب التحدث معك"
```

---

### 6.2.2 dominance_act.yaml

```yaml
signal: DOMINANCE_ACT
weight: 0.6
patterns:
  en:
    - "you should .*"
    - "do this for me"
  es:
    - "deberías .*"
  pt:
    - "você deve .*"
  ar:
    - "يجب عليك"
```

---

### 6.2.3 exclusivity.yaml

```yaml
signal: EXCLUSIVITY
weight: 0.7
patterns:
  en:
    - "only you"
    - "no one else"
  es:
    - "solo tú"
  pt:
    - "só você"
  ar:
    - "فقط أنت"
```

---

## 6.3 Signal → Strategy 的反向学习闭环

### 6.3.1 数据采集结构

```json
{
  "text": "...",
  "signals": ["FLIRT_SIGNAL", "FORWARD_REFERENCE"],
  "interaction_frame": "M",
  "chosen_strategy": "playful_tease",
  "outcome": "accepted | rejected | repaired",
  "stage": 3
}
```

---

### 6.3.2 学习目标

- 在给定 Signals + Stage 下
- 学习：
  - 哪个 Strategy 成功率最高
  - 哪个 Strategy 易触发 Recovery / Exit

---

### 6.3.3 Offline 统计 → Online 使用

```text
Signals + Stage
 → Top-K successful strategies
 → 更新 Strategy Prior
```

策略生成时：

```python
prior = strategy_prior[signal_set][stage]
strategy = sample(prior)
```

---

## 6.4 完整闭环总结

```text
Text
 ↓
Signal Detector (multi-lang rules)
 ↓
Interaction Frame (IR)
 ↓
Allowed Strategy Set (Stage × Frame)
 ↓
Strategy Generator (with priors)
 ↓
FSM / Boundary
 ↓
Outcome Logging
 ↺ (back to Signal → Strategy learning)
```

---

> 至此，系统形成：
> **Signal → Frame → Strategy → Outcome → Learning** 的完整可进化闭环

