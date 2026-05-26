"""Fixed linear heuristic baseline for landing-action selection."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Sequence

from tetris_env.action_space import decode_action
from tetris_env.core import (
    Placement,
    clear_lines,
    find_drop_y,
    place_piece,
)
from tetris_env.features import feature_summary

from .base import ActionResult


@dataclass(frozen=True)
class V0Weights:
    lines_cleared: float = 1.00
    holes: float = -0.72
    aggregate_height: float = -0.36
    max_height: float = -0.30
    bumpiness: float = -0.18
    wells: float = -0.04


WEIGHTS = V0Weights()


class HeuristicV0Agent:
    name = "heuristic_v0"
    version = "v0"

    def __init__(self, seed: int | None = None):
        self.seed = seed
        self.last_decision_info = None

    def _simulate(self, observation: Dict[str, Any], action: int) -> tuple[list[list[int]], int] | None:
        board = observation["board"]
        piece = observation["current_piece"]
        rotation, x = decode_action(action)
        y = find_drop_y(board, piece, rotation, x)
        if y is None:
            return None
        placed = place_piece(board, Placement(piece, rotation, x, y))
        return clear_lines(placed)

    def _score(self, observation: Dict[str, Any], action: int) -> tuple[float, Dict[str, Any]]:
        simulated = self._simulate(observation, action)
        if simulated is None:
            return float("-inf"), {}
        board, lines = simulated
        features = feature_summary(board, lines)
        terms = {
            "lines_cleared": WEIGHTS.lines_cleared * features["lines_cleared"],
            "holes": WEIGHTS.holes * features["holes"],
            "aggregate_height": WEIGHTS.aggregate_height * features["aggregate_height"],
            "max_height": WEIGHTS.max_height * features["max_height"],
            "bumpiness": WEIGHTS.bumpiness * features["bumpiness"],
            "wells": WEIGHTS.wells * features["wells"],
        }
        score = sum(terms.values())
        return score, {"features": features, "terms": terms}

    def act(self, obs: Dict[str, Any], legal_actions: Sequence[int] | None = None) -> ActionResult:
        legal = list(legal_actions if legal_actions is not None else obs["legal_actions"])
        if not legal:
            raise ValueError("no legal actions available")
        scored = []
        for action in legal:
            score, breakdown = self._score(obs, action)
            scored.append({"action": action, "score": score, "score_breakdown": breakdown})
        scored.sort(key=lambda item: (item["score"], -item["action"]), reverse=True)
        best = scored[0]
        decision_info = {
            "method": "heuristic_v0",
            "reason": "fixed one-step linear board evaluation",
            "selected_action": best["action"],
            "score": best["score"],
            "score_breakdown": best["score_breakdown"],
            "top_candidates": [
                {"action": item["action"], "score": item["score"]} for item in scored[:3]
            ],
        }
        self.last_decision_info = decision_info
        return best["action"], decision_info
