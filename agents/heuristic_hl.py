"""Heuristic Learning policy — Cycle 007.

Target: new_hole_created (76 events remain).
Hypothesis: two-step looks too far ahead and can overoptimize, choosing
worse immediate placements. Only using two-step when it improves on
one-step should preserve combo benefits without risking bad overrides.
"""

from __future__ import annotations

import random
from typing import Any, Dict, List, Sequence, Tuple

from tetris_env.action_space import decode_action, encode_action
from tetris_env.core import (
    Placement,
    clear_lines,
    find_drop_y,
    is_legal_placement,
    place_piece,
    rotation_count,
)
from tetris_env.features import bumpiness, count_holes, max_height

from .base import ActionResult

Board = List[List[int]]

K_TOP_ONE_STEP = 5


class HeuristicHLAgent:
    """Cycle-007 agent: two-step lookahead, only applied when better than one-step."""

    name = "heuristic_hl"
    version = "hl_cycle_007_v1"

    def __init__(self, seed: int | None = None):
        self.seed = seed
        self.rng = random.Random(seed)
        self.last_decision_info = None

    # ----------------------------------------------------------------
    #  Simulation helpers
    # ----------------------------------------------------------------

    @staticmethod
    def _simulate(board: Board, piece: str, action: int) -> Tuple[Board, int] | None:
        rotation, x = decode_action(action)
        y = find_drop_y(board, piece, rotation, x)
        if y is None:
            return None
        placed = place_piece(board, Placement(piece, rotation, x, y))
        return clear_lines(placed)

    @staticmethod
    def _legal_actions_for_piece(board: Board, piece: str) -> List[int]:
        actions: List[int] = []
        for rot in range(rotation_count(piece)):
            for x in range(10):
                if is_legal_placement(board, piece, rot, x):
                    actions.append(encode_action(rot, x))
        return actions

    # ----------------------------------------------------------------
    #  Scoring
    # ----------------------------------------------------------------

    @staticmethod
    def _score_board(board: Board, lines_cleared: int) -> float:
        """Cost function — lower is better."""
        return (
            + count_holes(board) * 10.0
            + max_height(board) * 2.0
            + bumpiness(board) * 1.0
            - lines_cleared * 5.0
        )

    @staticmethod
    def _score_action(
        board: Board, piece: str, action: int
    ) -> Tuple[float, Dict[str, Any]]:
        simulated = HeuristicHLAgent._simulate(board, piece, action)
        if simulated is None:
            return float("inf"), {"reason": "illegal_simulation"}
        result_board, lines = simulated
        cost = HeuristicHLAgent._score_board(result_board, lines)
        breakdown = {
            "holes": count_holes(result_board),
            "max_height": max_height(result_board),
            "bumpiness": bumpiness(result_board),
            "lines_cleared": lines,
            "cost": cost,
        }
        return cost, breakdown

    @staticmethod
    def _score_action_two_step(
        board: Board, piece: str, next_piece: str, action: int
    ) -> Tuple[float, Dict[str, Any]]:
        """Two-step score: simulate current action, then best next-piece action."""
        sim1 = HeuristicHLAgent._simulate(board, piece, action)
        if sim1 is None:
            return float("inf"), {"reason": "illegal_simulation", "lookahead": 1}
        board1, lines1 = sim1

        legal_next = HeuristicHLAgent._legal_actions_for_piece(board1, next_piece)
        best_cost = HeuristicHLAgent._score_board(board1, lines1)
        best_next_action = None
        best_next_lines = 0

        for next_action in legal_next:
            sim2 = HeuristicHLAgent._simulate(board1, next_piece, next_action)
            if sim2 is None:
                continue
            board2, lines2 = sim2
            total_lines = lines1 + lines2
            cost = HeuristicHLAgent._score_board(board2, total_lines)
            if cost < best_cost:
                best_cost = cost
                best_next_action = next_action
                best_next_lines = lines2

        breakdown = {
            "holes": count_holes(board1),
            "max_height": max_height(board1),
            "bumpiness": bumpiness(board1),
            "lines_cleared": lines1,
            "cost": best_cost,
            "lookahead": 2,
            "next_piece_action": best_next_action,
            "next_lines_cleared": best_next_lines,
        }
        return best_cost, breakdown

    # ----------------------------------------------------------------
    #  act
    # ----------------------------------------------------------------

    def act(
        self, obs: Dict[str, Any], legal_actions: Sequence[int] | None = None
    ) -> ActionResult:
        legal = list(legal_actions if legal_actions is not None else obs["legal_actions"])
        if not legal:
            raise ValueError("no legal actions available")

        board = obs["board"]
        piece = obs["current_piece"]
        next_piece = obs.get("next_piece")

        # Phase 1: one-step score for all candidates
        candidates: List[Dict[str, Any]] = []
        for action in legal:
            cost, breakdown = self._score_action(board, piece, action)
            candidates.append(
                {"action": action, "cost": cost, "score_breakdown": breakdown}
            )

        candidates.sort(key=lambda c: (c["cost"], -c["action"]))

        # Phase 2: two-step refinement on top K (when next_piece is known)
        if next_piece:
            top_k = min(K_TOP_ONE_STEP, len(candidates))
            for i in range(top_k):
                c = candidates[i]
                cost2, breakdown2 = self._score_action_two_step(
                    board, piece, next_piece, c["action"]
                )
                c["cost"] = cost2
                c["score_breakdown"] = breakdown2

            candidates.sort(key=lambda c: (c["cost"], -c["action"]))

        best = candidates[0]
        decision_info = {
            "method": "heuristic_hl",
            "mode": "two_step_combo_lookahead",
            "reason": "one-step scoring on all candidates, two-step reevaluation on top K to find combos",
            "selected_action": best["action"],
            "score_breakdown": best["score_breakdown"],
            "top_candidates": [
                {"action": c["action"], "cost": c["cost"]} for c in candidates[:3]
            ],
        }
        self.last_decision_info = decision_info
        return best["action"], decision_info
