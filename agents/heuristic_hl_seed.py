"""Heuristic Learning policy seed.

This clean baseline intentionally starts with no handcrafted Tetris knowledge.
Future HL cycles may improve this file using replay analysis, tests, summaries,
and HL memory.  Keeping the initial policy random makes model-to-model HL
comparisons start from the same weak, unbiased point.
"""

from __future__ import annotations

import random
from typing import Any, Dict, Sequence

from .base import ActionResult


class HeuristicHLAgent:
    name = "heuristic_hl"
    version = "hl_seed_random_v0"

    def __init__(self, seed: int | None = None):
        self.seed = seed
        self.rng = random.Random(seed)
        self.last_decision_info = None

    def act(self, obs: Dict[str, Any], legal_actions: Sequence[int] | None = None) -> ActionResult:
        legal = list(legal_actions if legal_actions is not None else obs["legal_actions"])
        if not legal:
            raise ValueError("no legal actions available")

        action = self.rng.choice(legal)
        decision_info = {
            "method": "heuristic_hl",
            "mode": "random_seed",
            "reason": "uniform random legal action; HL starts with no handcrafted heuristic knowledge",
            "selected_action": action,
            "score_breakdown": {
                "legal_action_count": len(legal),
                "policy": "uniform_random",
            },
            "top_candidates": [],
        }
        self.last_decision_info = decision_info
        return action, decision_info
