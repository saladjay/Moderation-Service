# =====================================================
# Signal Detector / Strategy Prior / Replay Simulator
# High-level engineering skeleton (Python)
# =====================================================

from dataclasses import dataclass, field
from typing import List, Dict, Any, Tuple
import yaml
import math
import random

# -----------------------------
# 1. Signal Detector
# -----------------------------

@dataclass
class SignalRule:
    signal: str
    weight: float
    patterns: Dict[str, List[str]]  # lang -> regex/pattern list


class SignalDetector:
    def __init__(self, rule_files: List[str]):
        self.rules: List[SignalRule] = []
        self.load_rules(rule_files)

    def load_rules(self, rule_files: List[str]):
        for path in rule_files:
            with open(path, 'r', encoding='utf-8') as f:
                raw = yaml.safe_load(f)
                self.rules.append(
                    SignalRule(
                        signal=raw['signal'],
                        weight=raw.get('weight', 1.0),
                        patterns=raw['patterns']
                    )
                )

    def detect(self, text: str, lang: str) -> Dict[str, float]:
        """Return detected signals with aggregated score"""
        text_l = text.lower()
        scores: Dict[str, float] = {}

        for rule in self.rules:
            for pat in rule.patterns.get(lang, []):
                if pat in text_l:
                    scores[rule.signal] = scores.get(rule.signal, 0.0) + rule.weight
        return scores


# -----------------------------
# 2. Signal -> Interaction Frame
# -----------------------------

FRAME_THRESHOLDS = {
    'S': 0.3,
    'M': 0.7
}

RISKY_SIGNALS = {
    'SEXUAL_REFERENCE', 'DOMINANCE_ACT', 'EXCLUSIVITY',
    'EMOTIONAL_CLAIM', 'FUTURE_COMMITMENT'
}


def infer_interaction_frame(signal_scores: Dict[str, float]) -> str:
    if not signal_scores:
        return 'S'

    max_signal = max(signal_scores.items(), key=lambda x: x[1])
    total = sum(signal_scores.values())

    if max_signal[0] in RISKY_SIGNALS or total >= FRAME_THRESHOLDS['M']:
        return 'R'
    if total >= FRAME_THRESHOLDS['S']:
        return 'M'
    return 'S'


# -----------------------------
# 3. Strategy Prior Manager
# -----------------------------

@dataclass
class StrategyStat:
    success: int = 0
    failure: int = 0

    def score(self, alpha=1.0, beta=1.0) -> float:
        # Bayesian smoothing (Beta prior)
        return (self.success + alpha) / (self.success + self.failure + alpha + beta)


class StrategyPrior:
    def __init__(self):
        # key: (frozenset(signals), stage) -> strategy -> stats
        self.stats: Dict[Tuple[frozenset, int], Dict[str, StrategyStat]] = {}

    def update(self, signals: List[str], stage: int, strategy: str, outcome: str):
        key = (frozenset(signals), stage)
        if key not in self.stats:
            self.stats[key] = {}
        if strategy not in self.stats[key]:
            self.stats[key][strategy] = StrategyStat()

        if outcome == 'accepted':
            self.stats[key][strategy].success += 1
        else:
            self.stats[key][strategy].failure += 1

    def get_prior(self, signals: List[str], stage: int) -> Dict[str, float]:
        key = (frozenset(signals), stage)
        if key not in self.stats:
            return {}
        return {
            s: stat.score()
            for s, stat in self.stats[key].items()
        }


# -----------------------------
# 4. Replay / Simulation Engine
# -----------------------------

@dataclass
class DialogueTurn:
    text: str
    lang: str
    stage: int
    outcome: str
    chosen_strategy: str


class ReplaySimulator:
    def __init__(self, detector: SignalDetector, prior: StrategyPrior):
        self.detector = detector
        self.prior = prior

    def replay(self, turns: List[DialogueTurn]):
        logs = []
        for t in turns:
            signals = self.detector.detect(t.text, t.lang)
            frame = infer_interaction_frame(signals)
            self.prior.update(
                signals=list(signals.keys()),
                stage=t.stage,
                strategy=t.chosen_strategy,
                outcome=t.outcome
            )
            logs.append({
                'text': t.text,
                'signals': signals,
                'frame': frame,
                'strategy': t.chosen_strategy,
                'outcome': t.outcome
            })
        return logs


# -----------------------------
# 5. Strategy Sampling (Online)
# -----------------------------

def sample_strategy(prior: Dict[str, float], temperature: float = 0.7) -> str:
    if not prior:
        return None
    items = list(prior.items())
    strategies, scores = zip(*items)
    probs = [math.exp(s / temperature) for s in scores]
    total = sum(probs)
    probs = [p / total for p in probs]
    return random.choices(strategies, probs)[0]


# =====================================================
# End of skeleton
# =====================================================
