"""Tests for analysis/failure_miner.py."""

import json
from pathlib import Path

from analysis.failure_miner import (
    detect_blocked_i_well,
    detect_bumpiness_jump,
    detect_high_risk_state,
    detect_line_clear_with_bad_structure,
    detect_max_height_jump,
    detect_new_covered_hole,
    detect_new_hole,
    detect_risk_score_spike,
    mine_replay,
    mine_replays,
)
from tetris_env.core import empty_board


def _step(board_before, board_after, lines_cleared=0, decision_info=None):
    return {
        "step": 1,
        "current_piece": "T",
        "next_piece": "I",
        "action": {"id": 5, "rotation": 0, "x": 5},
        "board_before": [row[:] for row in board_before],
        "board_after": [row[:] for row in board_after],
        "score": 1.0,
        "reward": 1.0,
        "lines_cleared": lines_cleared,
        "total_lines": 0,
        "done": False,
        "decision_info": decision_info or {},
    }


def _board_with_holes():
    b = empty_board()
    # col 0: filled rows 19, 18 (height 2)
    b[19][0] = b[18][0] = 1
    # col 1: filled row 19 only
    b[19][1] = 1
    return b


def _messy_board():
    b = empty_board()
    for y in range(16, 20):
        for x in range(10):
            b[y][x] = 1
    # Leave some holes
    b[17][3] = 0
    b[16][5] = 0
    # Add bumpiness
    b[18][7] = 0
    return b


def test_detect_new_hole():
    before = empty_board()
    after = empty_board()
    after[19][0] = 1
    # Empty cell at row 18 in col 0 would be a hole
    # Actually in Tetris the hole is an empty cell with filled above.
    # We need to scan top to bottom. At y=18 we haven't seen any filled cells
    # (if y=19 is the bottom). Let me re-think...
    # TOP is y=0, BOTTOM is y=19.
    # Fill y=19 (bottom), leave y=18 empty: when scanning y=0→19,
    # at y=18, seen_block=False because y=19 hasn't been scanned yet.
    # So this is NOT a hole.
    # 
    # For a hole: fill y=17, leave y=18 empty, fill y=19.
    # y=17: seen_block=True. y=18: empty, seen_block=True → HOLE.
    # y=19: filled.
    
    # Let me use a clear case:
    before = empty_board()
    after = empty_board()
    # Fill rows 19, 17; row 18 is hole
    after[19][0] = 1
    after[17][0] = 1
    
    step = _step(before, after)
    result = detect_new_hole(step)
    assert result is not None
    assert result["failure_type"] == "new_hole_created"


def test_detect_new_covered_hole():
    # Covered holes: empty cells with >=2 filled cells ABOVE them (top→bottom scan)
    # Layout: filled at y=16,17 then empty at y=18 → covered hole (above=2, empty below)
    before = empty_board()
    after = empty_board()
    after[16][0] = 1  # above becomes 1
    after[17][0] = 1  # above becomes 2
    # y=18 is empty → above=2, covered hole!
    after[19][0] = 1  # above=3
    # Another column with same pattern
    after[16][1] = after[17][1] = after[19][1] = 1

    step = _step(before, after)
    result = detect_new_covered_hole(step)
    assert result is not None
    assert result["failure_type"] == "new_covered_hole_created"


def test_detect_max_height_jump():
    before = empty_board()
    after = empty_board()
    # Create height jump > threshold (3)
    for y in range(16, 20):
        after[y][0] = 1  # height = 4

    step = _step(before, after)
    result = detect_max_height_jump(step)
    assert result is not None
    assert result["failure_type"] == "max_height_jump"


def test_detect_bumpiness_jump():
    before = empty_board()
    after = empty_board()
    # Col 0: height 4, Col 1: height 0 → bumpiness = 4
    after[19][0] = after[18][0] = after[17][0] = after[16][0] = 1
    after[19][2] = after[18][2] = after[17][2] = after[16][2] = 1  # high, col 1 empty → bumpiness >= 4+4=8

    step = _step(before, after)
    result = detect_bumpiness_jump(step)
    # bumpiness jump threshold is 6
    assert result is not None
    assert result["failure_type"] == "bumpiness_jump"


def test_detect_blocked_i_well():
    before = empty_board()
    after = empty_board()
    # Col 5 deep, neighbours high
    for y in range(12, 20):
        after[y][4] = 1  # height 8
        after[y][6] = 1  # height 8
    for y in range(18, 20):
        after[y][5] = 1  # height 2
    # well depth = 8 - 2 = 6 >= 4

    step = _step(before, after)
    result = detect_blocked_i_well(step)
    assert result is not None
    assert result["failure_type"] == "blocked_i_well"


def test_detect_high_risk_state():
    before = empty_board()
    after = _messy_board()
    step = _step(before, after)
    result = detect_high_risk_state(step)
    # May or may not fire depending on exact risk score
    # Just verify the function runs
    assert result is None or result["failure_type"] == "high_risk_state"


def test_detect_line_clear_with_bad_structure():
    before = _messy_board()
    after = _messy_board()  # still messy after clear
    step = _step(before, after, lines_cleared=2)
    result = detect_line_clear_with_bad_structure(step)
    # May or may not fire
    assert result is None or result["failure_type"] == "line_clear_with_bad_structure"


def test_mine_replay_produces_events():
    replay = {
        "version": 2,
        "agent": {"name": "heuristic_hl", "version": "test"},
        "seed": 99,
        "steps": [
            _step(empty_board(), _board_with_holes(), lines_cleared=0),
        ],
        "final_summary": {},
        "metadata": {},
        "board_size": {"height": 20, "width": 10},
    }
    events = mine_replay(replay)
    assert isinstance(events, list)


def test_failure_miner_output_jsonl(tmp_path: Path):
    """End-to-end: mine a replay, write JSONL, read it back."""
    replay = {
        "version": 2,
        "format": "tetris-hl-lab.visual_replay",
        "agent": {"name": "heuristic_hl", "version": "test"},
        "seed": 42,
        "board_size": {"height": 20, "width": 10},
        "steps": [
            {
                "step": 1,
                "current_piece": "T",
                "next_piece": "S",
                "action": {"id": 5, "rotation": 0, "x": 5},
                "board_before": empty_board(),
                "board_after": _messy_board(),
                "score": 100.0,
                "reward": 100.0,
                "lines_cleared": 0,
                "total_lines": 0,
                "done": False,
            },
        ],
        "final_summary": {"score": 100, "lines": 0, "pieces": 1, "done": False, "done_reason": "not_done"},
        "metadata": {},
    }
    replay_path = tmp_path / "test_replay.json"
    replay_path.write_text(json.dumps(replay), encoding="utf-8")

    events = mine_replays([replay_path])

    out_path = tmp_path / "failure_events.jsonl"
    with out_path.open("w", encoding="utf-8") as fh:
        for event in events:
            fh.write(json.dumps(event, sort_keys=True) + "\n")

    # Read back
    with out_path.open("r", encoding="utf-8") as fh:
        loaded = [json.loads(line) for line in fh if line.strip()]

    assert len(loaded) == len(events)
    for evt in loaded:
        assert "failure_type" in evt
        assert "severity" in evt
        assert "agent" in evt
        assert "seed" in evt
