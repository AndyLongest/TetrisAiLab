"""Stable Tetris board mechanics for the experiment environment."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Sequence, Tuple

BOARD_HEIGHT = 20
BOARD_WIDTH = 10
PIECE_TYPES = ("I", "O", "T", "S", "Z", "J", "L")
Cell = Tuple[int, int]
Board = List[List[int]]


BASE_SHAPES: Dict[str, Sequence[Cell]] = {
    "I": ((0, 1), (1, 1), (2, 1), (3, 1)),
    "O": ((1, 0), (2, 0), (1, 1), (2, 1)),
    "T": ((1, 0), (0, 1), (1, 1), (2, 1)),
    "S": ((1, 0), (2, 0), (0, 1), (1, 1)),
    "Z": ((0, 0), (1, 0), (1, 1), (2, 1)),
    "J": ((0, 0), (0, 1), (1, 1), (2, 1)),
    "L": ((2, 0), (0, 1), (1, 1), (2, 1)),
}


def empty_board() -> Board:
    return [[0 for _ in range(BOARD_WIDTH)] for _ in range(BOARD_HEIGHT)]


def _normalize(cells: Iterable[Cell]) -> Tuple[Cell, ...]:
    cells = tuple(cells)
    min_x = min(x for x, _ in cells)
    min_y = min(y for _, y in cells)
    return tuple(sorted((x - min_x, y - min_y) for x, y in cells))


def _rotate_clockwise(cells: Sequence[Cell]) -> Tuple[Cell, ...]:
    return _normalize((y, -x) for x, y in cells)


def _build_rotations() -> Dict[str, Tuple[Tuple[Cell, ...], ...]]:
    rotations: Dict[str, Tuple[Tuple[Cell, ...], ...]] = {}
    for piece, base in BASE_SHAPES.items():
        seen = []
        current = _normalize(base)
        for _ in range(4):
            if current not in seen:
                seen.append(current)
            current = _rotate_clockwise(current)
        rotations[piece] = tuple(seen)
    return rotations


PIECE_ROTATIONS = _build_rotations()


@dataclass(frozen=True)
class Placement:
    piece: str
    rotation: int
    x: int
    y: int


def rotation_count(piece: str) -> int:
    return len(PIECE_ROTATIONS[piece])


def piece_cells(piece: str, rotation: int) -> Tuple[Cell, ...]:
    rotations = PIECE_ROTATIONS[piece]
    return rotations[rotation % len(rotations)]


def piece_size(piece: str, rotation: int) -> Tuple[int, int]:
    cells = piece_cells(piece, rotation)
    return max(x for x, _ in cells) + 1, max(y for _, y in cells) + 1


def collides(board: Board, piece: str, rotation: int, x: int, y: int) -> bool:
    for dx, dy in piece_cells(piece, rotation):
        bx = x + dx
        by = y + dy
        if bx < 0 or bx >= BOARD_WIDTH or by >= BOARD_HEIGHT:
            return True
        if by >= 0 and board[by][bx]:
            return True
    return False


def find_drop_y(board: Board, piece: str, rotation: int, x: int) -> int | None:
    width, _ = piece_size(piece, rotation)
    if x < 0 or x + width > BOARD_WIDTH:
        return None

    y = -4
    while not collides(board, piece, rotation, x, y + 1):
        y += 1
    return y if not collides(board, piece, rotation, x, y) else None


def is_legal_placement(board: Board, piece: str, rotation: int, x: int) -> bool:
    y = find_drop_y(board, piece, rotation, x)
    if y is None:
        return False
    return all(y + dy >= 0 for _, dy in piece_cells(piece, rotation))


def place_piece(board: Board, placement: Placement) -> Board:
    new_board = [row[:] for row in board]
    for dx, dy in piece_cells(placement.piece, placement.rotation):
        bx = placement.x + dx
        by = placement.y + dy
        if by < 0:
            raise ValueError("placement would lock above the board")
        new_board[by][bx] = 1
    return new_board


def clear_lines(board: Board) -> Tuple[Board, int]:
    remaining = [row for row in board if not all(row)]
    cleared = BOARD_HEIGHT - len(remaining)
    new_rows = [[0 for _ in range(BOARD_WIDTH)] for _ in range(cleared)]
    return new_rows + [row[:] for row in remaining], cleared


def column_heights(board: Board) -> List[int]:
    heights = []
    for x in range(BOARD_WIDTH):
        height = 0
        for y in range(BOARD_HEIGHT):
            if board[y][x]:
                height = BOARD_HEIGHT - y
                break
        heights.append(height)
    return heights


def count_holes(board: Board) -> int:
    holes = 0
    for x in range(BOARD_WIDTH):
        seen_block = False
        for y in range(BOARD_HEIGHT):
            if board[y][x]:
                seen_block = True
            elif seen_block:
                holes += 1
    return holes


def bumpiness(board: Board) -> int:
    heights = column_heights(board)
    return sum(abs(a - b) for a, b in zip(heights, heights[1:]))


def aggregate_height(board: Board) -> int:
    return sum(column_heights(board))
