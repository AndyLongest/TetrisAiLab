from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tetris_env.replay import load_replay


def render_board(board: List[List[int]]) -> str:
    rows = ["+" + "-" * len(board[0]) + "+"]
    rows.extend("|" + "".join("#" if cell else "." for cell in row) + "|" for row in board)
    rows.append("+" + "-" * len(board[0]) + "+")
    return "\n".join(rows)


def render_decision(decision_info: Dict[str, Any] | None) -> str:
    if not decision_info:
        return ""
    lines = []
    reason = decision_info.get("reason")
    if reason:
        lines.append(f"reason: {reason}")
    breakdown = decision_info.get("score_breakdown")
    if breakdown:
        compact = json.dumps(breakdown, sort_keys=True)
        lines.append(f"score_breakdown: {compact}")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("replay")
    parser.add_argument("--fps", type=float, default=5.0)
    parser.add_argument("--no-clear", action="store_true")
    args = parser.parse_args()

    replay = load_replay(args.replay)
    if replay.get("version") != 2:
        raise SystemExit("play_replay.py requires visual replay format version 2")

    delay = 0.0 if args.fps <= 0 else 1.0 / args.fps
    agent = replay["agent"]
    summary = replay["final_summary"]

    for step in replay["steps"]:
        if not args.no_clear:
            os.system("cls" if os.name == "nt" else "clear")
        action = step["action"]
        print(f"agent={agent['name']} version={agent.get('version', 'unknown')} seed={replay['seed']}")
        print(
            f"step={step['step']} score={step['score']} lines={step['total_lines']} "
            f"current={step['current_piece']} next={step['next_piece']} "
            f"action=rotation:{action['rotation']} x:{action['x']} id:{action['id']}"
        )
        print(render_board(step["board_after"]))
        decision = render_decision(step.get("decision_info"))
        if decision:
            print(decision)
        time.sleep(delay)

    print(
        f"final score={summary['score']} lines={summary['lines']} "
        f"pieces={summary['pieces']} done_reason={summary['done_reason']}"
    )


if __name__ == "__main__":
    main()
