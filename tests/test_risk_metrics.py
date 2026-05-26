"""Tests for analysis/risk_metrics.py."""

import pytest

from analysis.risk_metrics import (
    aggregate_height,
    blocked_well_score,
    bumpiness,
    column_heights,
    covered_holes,
    danger_zone,
    holes,
    max_height,
    metrics_dict,
    risk_breakdown,
    risk_score,
    well_depths,
)
from tetris_env.core import BOARD_HEIGHT, BOARD_WIDTH, empty_board


def _board_from_heights(heights):
    """Build a flat-surface board given per-column heights (bottom-filled)."""
    board = empty_board()
    for x, h in enumerate(heights):
        for y in range(BOARD_HEIGHT - h, BOARD_HEIGHT):
            board[y][x] = 1
    return board


def _board_with_holes():
    """Board with known holes: some columns have gaps."""
    b = empty_board()
    # Col 0: filled row 19 only (height 1)
    b[19][0] = 1
    # Col 1: filled rows 19, 18, 17 (height 3, no hole)
    b[19][1] = b[18][1] = b[17][1] = 1
    # Col 2: filled rows 19, 17 (height 3, hole at row 18)
    b[19][2] = b[17][2] = 1
    return b


def test_column_heights_empty():
    board = empty_board()
    assert column_heights(board) == [0] * BOARD_WIDTH


def test_column_heights_filled():
    board = _board_from_heights([3, 5, 1, 2, 0, 0, 4, 3, 2, 1])
    assert column_heights(board) == [3, 5, 1, 2, 0, 0, 4, 3, 2, 1]


def test_aggregate_height():
    board = _board_from_heights([3, 5, 1, 2])
    # Only 4 columns have height, rest 0
    heights = [3, 5, 1, 2] + [0] * 6
    assert aggregate_height(board) == sum(heights)


def test_max_height():
    board = _board_from_heights([3, 5, 1, 2])
    assert max_height(board) == 5


def test_holes_empty_board():
    assert holes(empty_board()) == 0


def test_holes_with_holes():
    board = _board_with_holes()
    # Col 0: filled at row 19, no empty below filled → 0 holes
    # Col 1: filled rows 17-19, no holes
    # Col 2: filled at 19 then 17, empty at 18 below filled → 1 hole
    assert holes(board) == 1


def test_covered_holes():
    board = empty_board()
    # Create a hole under >= 2 filled cells
    board[19][0] = 1
    board[18][0] = 1
    board[17][0] = 1
    # Row 16 is empty in col 0 → that's a covered hole (2 cells above it)
    # Actually we need: filled at 19, 18, 17; 16 is empty → above=3 for the empty at 16
    # Also rows 15-0 are empty in col 0 → each has above=3 → all are covered holes
    # Wait, let me recheck the logic.
    # for y from 0 to 19:
    #   y=0: board[0][0]=0, above=0 → no
    #   ...
    #   y=16: board[16][0]=0, above=0 → no (because we scan from top to bottom)
    # Actually the scan goes y=0 (top) to y=19 (bottom). We haven't seen any filled cells
    # until y=17. So at y=16, above=0. At y=17, board[17][0]=1, above=1.
    # At y=18, board[18][0]=1, above=2.
    # At y=19, board[19][0]=1, above=3.
    # 
    # Wait, there's a hole only at y=16? No - the scan goes from y=0 to y=19.
    # When we reach y=17, above=1. Then at y=18, above=2. At y=19, above=3.
    # But rows 0-16 are empty. When we reach them, above=0 (no filled cells seen yet).
    # So covered_holes = 0 here because the scan is top-to-bottom, not bottom-to-top.
    #
    # Hmm, actually the holes function in features.py scans from top to bottom.
    # When it reaches y=16, it hasn't seen any filled cell yet (y=17 is below).
    # So y=16 is not a hole by the standard definition.
    #
    # The hole is at y=16, but... wait, the scan goes y=0 first (top of board).
    # So y=0..y=16 are scanned first, and at that point `seen_block` is False.
    # When we reach y=17, `seen_block` becomes True.
    # Then at y=18 and y=19, since `seen_block` is True and the cell is filled, no hole.
    #
    # There are NO holes in this configuration because the empty cells at y=0..16
    # are ABOVE the filled cells. A "hole" in Tetris is an empty cell with a
    # filled cell ABOVE it.
    #
    # Let me create a real hole: fill y=19, y=17, y=16 but leave y=18 empty.
    # Then when scanning: y=0..y=15: seen_block=False. y=16: filled, seen_block=True.
    # y=17: filled. y=18: empty, seen_block=True → HOLE!
    # y=19: filled.
    
    b2 = empty_board()
    b2[19][0] = 1
    b2[17][0] = 1
    b2[16][0] = 1
    # Row 18 is empty, hole at y=18
    
    # For covered_holes: when scanning y=0 to 19 in col 0:
    # y=0..15: above=0
    # y=16: filled, above=1
    # y=17: filled, above=2
    # y=18: empty, above=2 >= 2 → covered hole
    # y=19: filled, above=3
    
    assert covered_holes(b2) >= 1


def test_well_depths():
    board = _board_from_heights([5, 3, 5, 5, 1, 3, 0, 0, 2, 1])
    depths = well_depths(board)
    # Col 1 (3): left=5, right=5, wall=5, depth=2 → depth=2
    # Col 4 (1): left=5, right=3, wall=5, depth=4 → depth=4
    # Col 5 (3): left=1, right=0, wall=3, depth=0 (height 3 vs right 0, wall=3, diff=0)
    # Col 6 (0): left=3, right=0, wall=3, depth=3
    # Col 7 (0): left=0, right=2, wall=2, depth=2
    # Col 8 (2): left=0, right=1, wall=1, depth=0
    assert len(depths) == BOARD_WIDTH
    assert depths[1] == 2
    assert depths[4] == 4


def test_blocked_well_score():
    clean = empty_board()
    messy = _board_from_heights([5, 1, 5, 5, 1, 5, 5, 2, 5, 1])
    assert blocked_well_score(messy) > blocked_well_score(clean)


def test_danger_zone():
    clean = empty_board()
    assert danger_zone(clean) == 0

    board = empty_board()
    board[0][0] = 1
    board[6][5] = 1
    assert danger_zone(board) == 2


def test_risk_score_clean_vs_messy():
    clean = empty_board()
    messy = _board_from_heights([15, 1, 14, 2, 13, 3, 12, 4, 11, 5])
    assert risk_score(messy) > risk_score(clean) * 3


def test_risk_breakdown():
    board = _board_from_heights([10, 5, 10, 5, 10, 5, 10, 5, 10, 5])
    bd = risk_breakdown(board)
    assert "risk_score" in bd
    assert bd["risk_score"] == risk_score(board)


def test_metrics_dict():
    board = _board_from_heights([8, 6, 8, 6, 8, 6, 8, 6, 8, 6])
    md = metrics_dict(board)
    assert "holes" in md
    assert "covered_holes" in md
    assert "risk_score" in md
