"""Board feature extraction for agents and tests.

This module depends only on board data. It must not import agents.
"""

from __future__ import annotations

from typing import Dict, List

from .core import BOARD_HEIGHT, BOARD_WIDTH, Board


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


def aggregate_height(board: Board) -> int:
    return sum(column_heights(board))


def max_height(board: Board) -> int:
    heights = column_heights(board)
    return max(heights) if heights else 0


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
    return sum(abs(left - right) for left, right in zip(heights, heights[1:]))


def count_wells(board: Board) -> int:
    heights = column_heights(board)
    wells = 0
    for i, height in enumerate(heights):
        left = heights[i - 1] if i > 0 else BOARD_HEIGHT
        right = heights[i + 1] if i < BOARD_WIDTH - 1 else BOARD_HEIGHT
        depth = min(left, right) - height
        if depth > 1:
            wells += depth
    return wells


def row_transitions(board: Board) -> int:
    transitions = 0
    for row in board:
        last = 1
        for cell in row:
            if cell != last:
                transitions += 1
            last = cell
        if last == 0:
            transitions += 1
    return transitions


def col_transitions(board: Board) -> int:
    transitions = 0
    for x in range(BOARD_WIDTH):
        last = 1
        for y in range(BOARD_HEIGHT):
            cell = board[y][x]
            if cell != last:
                transitions += 1
            last = cell
        if last == 0:
            transitions += 1
    return transitions


def feature_summary(board: Board, lines_cleared: int) -> Dict[str, int]:
    return {
        "lines_cleared": lines_cleared,
        "holes": count_holes(board),
        "aggregate_height": aggregate_height(board),
        "max_height": max_height(board),
        "bumpiness": bumpiness(board),
        "wells": count_wells(board),
    }


def evaluate_board_basic(board: Board, lines_cleared: int) -> float:
    features = feature_summary(board, lines_cleared)
    return (
        1.0 * features["lines_cleared"]
        - 0.45 * features["holes"]
        - 0.20 * features["aggregate_height"]
        - 0.30 * features["max_height"]
        - 0.12 * features["bumpiness"]
    )
