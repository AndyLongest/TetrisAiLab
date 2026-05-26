"""Gym-like Tetris environment with landing actions."""

from __future__ import annotations

import random
from typing import Any, Dict, List, Tuple

from .action_space import decode_action, encode_action, inspect_action
from .core import (
    BOARD_HEIGHT,
    BOARD_WIDTH,
    PIECE_TYPES,
    Placement,
    Board,
    clear_lines,
    empty_board,
    find_drop_y,
    is_legal_placement,
    place_piece,
    rotation_count,
)


class SevenBag:
    def __init__(self, seed: int | None):
        self.rng = random.Random(seed)
        self.bag: List[str] = []

    def next(self) -> str:
        if not self.bag:
            self.bag = list(PIECE_TYPES)
            self.rng.shuffle(self.bag)
        return self.bag.pop()


class TetrisEnv:
    width = BOARD_WIDTH
    height = BOARD_HEIGHT

    def __init__(self):
        self.board: Board = empty_board()
        self.generator = SevenBag(None)
        self.current_piece = "I"
        self.next_piece = "O"
        self.done = False
        self.steps = 0
        self.lines_cleared = 0
        self.seed: int | None = None

    def reset(self, seed: int | None = None) -> Dict[str, Any]:
        self.seed = seed
        self.board = empty_board()
        self.generator = SevenBag(seed)
        self.current_piece = self.generator.next()
        self.next_piece = self.generator.next()
        self.done = False
        self.steps = 0
        self.lines_cleared = 0
        if not self.legal_actions():
            self.done = True
        return self.observation()

    def observation(self) -> Dict[str, Any]:
        return {
            "board": [row[:] for row in self.board],
            "current_piece": self.current_piece,
            "next_piece": self.next_piece,
            "legal_actions": self.legal_actions(),
        }

    def legal_actions(self) -> List[int]:
        if self.done:
            return []
        actions = []
        for rotation in range(rotation_count(self.current_piece)):
            for x in range(BOARD_WIDTH):
                if is_legal_placement(self.board, self.current_piece, rotation, x):
                    actions.append(encode_action(rotation, x))
        return actions

    def step(self, action: int) -> Tuple[Dict[str, Any], float, bool, Dict[str, Any]]:
        if self.done:
            return self.observation(), 0.0, True, {"error": "step_after_done"}

        inspection = inspect_action(self.board, self.current_piece, action)
        if not inspection.is_legal:
            self.done = True
            info = {
                "invalid_action": True,
                "invalid_reason": inspection.reason,
                "action": action,
            }
            return self.observation(), -100.0, True, info

        rotation, x = decode_action(action)
        y = find_drop_y(self.board, self.current_piece, rotation, x)
        assert y is not None
        placed = place_piece(self.board, Placement(self.current_piece, rotation, x, y))
        self.board, lines = clear_lines(placed)
        self.steps += 1
        self.lines_cleared += lines

        placed_piece = self.current_piece
        self.current_piece = self.next_piece
        self.next_piece = self.generator.next()
        if not self.legal_actions():
            self.done = True

        reward = 1.0 + float((lines * lines) * 100)
        info = {
            "invalid_action": False,
            "placed_piece": placed_piece,
            "placement": {"rotation": rotation, "x": x, "y": y},
            "lines_cleared": lines,
            "total_lines": self.lines_cleared,
            "steps": self.steps,
        }
        return self.observation(), reward, self.done, info

    def render_text(self) -> str:
        rows = []
        for row in self.board:
            rows.append("|" + "".join("#" if cell else "." for cell in row) + "|")
        footer = "+" + "-" * BOARD_WIDTH + "+"
        return "\n".join(rows + [footer, f"current={self.current_piece} next={self.next_piece}"])
