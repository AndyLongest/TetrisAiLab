"""Uniform random legal-action agent."""

from __future__ import annotations

import random
from typing import Any, Dict, Sequence

from .base import ActionResult


class RandomAgent:
    name = "random"
    version = "v0"

    def __init__(self, seed: int | None = None):
        self.rng = random.Random(seed)
        self.last_decision_info = None

    def act(self, obs: Dict[str, Any], legal_actions: Sequence[int] | None = None) -> ActionResult:
        legal = list(legal_actions if legal_actions is not None else obs["legal_actions"])
        if not legal:
            raise ValueError("no legal actions available")
        action = self.rng.choice(legal)
        decision_info = {
            "method": "random",
            "reason": "uniform_random_legal_action",
            "score_breakdown": {"legal_action_count": len(legal)},
        }
        self.last_decision_info = decision_info
        return action, decision_info
