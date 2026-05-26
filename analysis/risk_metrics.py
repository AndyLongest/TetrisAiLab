"""Board risk indicators for soft-failure detection.

Reuses stable feature extractors from tetris_env/features.py where possible.
All functions accept a Board (list[list[int]]) and return numeric scores.
"""

from __future__ import annotations

from typing import Dict, List

from tetris_env.core import BOARD_HEIGHT, BOARD_WIDTH, Board
from tetris_env.features import (
    aggregate_height as _aggregate_height,
    bumpiness as _bumpiness,
    column_heights as _column_heights,
    count_holes as _count_holes,
    count_wells as _count_wells,
    max_height as _max_height,
)


# ---------------------------------------------------------------
#  Individual metrics  (re-exported from core/features for safety)
# ---------------------------------------------------------------

def column_heights(board: Board) -> List[int]:
    return _column_heights(board)


def aggregate_height(board: Board) -> int:
    return _aggregate_height(board)


def max_height(board: Board) -> int:
    return _max_height(board)


def holes(board: Board) -> int:
    return _count_holes(board)


def bumpiness(board: Board) -> int:
    return _bumpiness(board)


def count_wells(board: Board) -> int:
    return _count_wells(board)


# ---------------------------------------------------------------
#  New / computed metrics
# ---------------------------------------------------------------

def covered_holes(board: Board) -> int:
    """Holes that are buried under >= 2 filled cells in the same column.

    A standard hole is every empty cell below the highest filled cell.
    A *covered* hole is one where the distance from the column top to
    the hole is at least 2 (i.e. you must clear >= 2 lines to expose it).
    """
    count = 0
    for x in range(BOARD_WIDTH):
        above = 0
        for y in range(BOARD_HEIGHT):
            if board[y][x]:
                above += 1
            elif above >= 2:
                count += 1
    return count


def well_depths(board: Board) -> List[int]:
    """Return the depth of each column considered a 'well'.

    A column is a well if its height is at least 2 cells lower than
    both neighbours (or board edges treated as height 0).
    """
    heights = _column_heights(board)
    depths: List[int] = []
    for i, h in enumerate(heights):
        left = heights[i - 1] if i > 0 else 0
        right = heights[i + 1] if i < BOARD_WIDTH - 1 else 0
        wall = max(left, right)
        if wall - h >= 2:
            depths.append(wall - h)
        else:
            depths.append(0)
    return depths


def blocked_well_score(board: Board) -> float:
    """Penalise wells whose adjacent columns are very tall.

    A deep well with tall neighbours is hard to fill without creating
    more holes.  Returns an aggregate score (not integer count).
    """
    heights = _column_heights(board)
    score = 0.0
    for i, h in enumerate(heights):
        left = max(heights[i - 1] if i > 0 else 0, 0)
        right = max(heights[i + 1] if i < BOARD_WIDTH - 1 else 0, 0)
        wall = max(left, right)
        depth = wall - h
        if depth >= 3:
            # quadratic penalty for deep wells beside tall stacks
            score += depth * depth * 0.5
        elif depth >= 2:
            score += depth * 1.0
    return score


def danger_zone(board: Board) -> int:
    """Count cells in the upper third of the board (rows 0-6)."""
    danger = 0
    danger_y = 7  # rows 0-6 (top 7 rows)
    for y in range(danger_y):
        for x in range(BOARD_WIDTH):
            if board[y][x]:
                danger += 1
    return danger


def risk_score(board: Board) -> float:
    """Explainable linear combination of risk indicators.

    Formula::

        risk =   8 * covered_holes
              + 5 * holes
              + 2 * max_height
              + 0.8 * aggregate_height
              + 1.2 * bumpiness
              + 4 * blocked_well_score
              + 10 * danger_zone
    """
    return (
        8.0 * covered_holes(board)
        + 5.0 * _count_holes(board)
        + 2.0 * _max_height(board)
        + 0.8 * _aggregate_height(board)
        + 1.2 * _bumpiness(board)
        + 4.0 * blocked_well_score(board)
        + 10.0 * danger_zone(board)
    )


def risk_breakdown(board: Board) -> Dict[str, float]:
    """Return a dict with each risk term for debugging / logging."""
    return {
        "covered_holes": covered_holes(board),
        "holes": _count_holes(board),
        "max_height": _max_height(board),
        "aggregate_height": _aggregate_height(board),
        "bumpiness": _bumpiness(board),
        "blocked_well_score": blocked_well_score(board),
        "danger_zone": danger_zone(board),
        "risk_score": risk_score(board),
    }


def metrics_dict(board: Board) -> Dict[str, float]:
    """Return a flat dict of all metrics for serialisation into replays."""
    return {
        "holes": _count_holes(board),
        "covered_holes": covered_holes(board),
        "aggregate_height": _aggregate_height(board),
        "max_height": _max_height(board),
        "bumpiness": _bumpiness(board),
        "well_depths_sum": sum(well_depths(board)),
        "blocked_well_score": blocked_well_score(board),
        "danger_zone": danger_zone(board),
        "risk_score": risk_score(board),
    }
