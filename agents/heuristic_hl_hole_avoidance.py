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
    version = "hl_seed_hole_avoidance_v1"

    def __init__(self, seed: int | None = None):
        self.seed = seed
        self.rng = random.Random(seed)
        self.last_decision_info = None

    def _count_new_holes(self, board: list[list[int]], current_piece: str, action: int) -> int:
        """Count holes that would be created by placing piece at given position."""
        from tetris_env.core import find_drop_y, piece_cells
        
        rotation = action // 10
        x = action % 10
        
        drop_y = find_drop_y(board, current_piece, rotation, x)
        if drop_y is None:
            return 999
        
        cells = piece_cells(current_piece, rotation)
        placed_positions = [(x + dx, drop_y + dy) for dx, dy in cells]
        
        new_holes = 0
        rows = len(board)
        
        for px, py in placed_positions:
            if py + 1 < rows and board[py + 1][px] == 0:
                if (px, py + 1) not in placed_positions:
                    new_holes += 1
        
        return new_holes

    def act(self, obs: Dict[str, Any], legal_actions: Sequence[int] | None = None) -> ActionResult:
        legal = list(legal_actions if legal_actions is not None else obs["legal_actions"])
        if not legal:
            raise ValueError("no legal actions available")

        board = obs["board"]
        current_piece = obs["current_piece"]
        
        best_action = legal[0]
        best_score = float("-inf")
        score_breakdowns = {}
        top_candidates = []
        
        for action in legal:
            new_holes = self._count_new_holes(board, current_piece, action)
            
            score = -new_holes * 10
            
            score_breakdowns[action] = {
                "new_holes": new_holes,
                "hole_penalty": -new_holes * 10,
                "total_score": score
            }
            
            if score > best_score:
                best_score = score
                best_action = action
            
            top_candidates.append((action, score))
        
        top_candidates.sort(key=lambda x: x[1], reverse=True)
        top_candidates = top_candidates[:5]
        
        decision_info = {
            "method": "heuristic_hl",
            "mode": "hole_avoidance",
            "reason": f"minimize hole creation; selected action with {score_breakdowns[best_action]['new_holes']} new holes",
            "selected_action": best_action,
            "score_breakdown": score_breakdowns[best_action],
            "top_candidates": [{"action": a, "score": s} for a, s in top_candidates],
        }
        self.last_decision_info = decision_info
        return best_action, decision_info
