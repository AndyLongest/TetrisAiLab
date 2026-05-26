"""Landing-action encoding helpers."""

from __future__ import annotations

from dataclasses import dataclass

from .core import BOARD_WIDTH, Board, find_drop_y, is_legal_placement, rotation_count


@dataclass(frozen=True)
class DecodedAction:
    action_id: int
    rotation: int
    x: int
    is_legal: bool
    reason: str | None = None


def encode_action(rotation: int, x: int) -> int:
    return rotation * BOARD_WIDTH + x


def decode_action(action_id: int) -> tuple[int, int]:
    if action_id < 0:
        raise ValueError("action_id must be non-negative")
    return divmod(action_id, BOARD_WIDTH)


def inspect_action(board: Board, piece: str, action_id: int) -> DecodedAction:
    rotation, x = decode_action(action_id)
    if rotation >= rotation_count(piece):
        return DecodedAction(action_id, rotation, x, False, "rotation_out_of_range")
    if x < 0 or x >= BOARD_WIDTH:
        return DecodedAction(action_id, rotation, x, False, "x_out_of_range")
    if find_drop_y(board, piece, rotation, x) is None:
        return DecodedAction(action_id, rotation, x, False, "out_of_bounds")
    if not is_legal_placement(board, piece, rotation, x):
        return DecodedAction(action_id, rotation, x, False, "locks_above_board")
    return DecodedAction(action_id, rotation, x, True)
