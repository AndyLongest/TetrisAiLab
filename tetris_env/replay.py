"""Replay persistence for deterministic experiment runs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Iterable, List

from .action_space import decode_action
from .core import BOARD_HEIGHT, BOARD_WIDTH
from .env import TetrisEnv


def save_replay(path: str | Path, replay: Dict[str, Any]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(replay, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def load_replay(path: str | Path) -> Dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def make_replay(seed: int, agent: str, actions: Iterable[int], metadata: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """Legacy compact replay constructor.

    Full visual replays are produced by ``make_visual_replay``. This compact
    shape stays available for old tests and quick reproducibility checks.
    """
    return {
        "version": 1,
        "seed": seed,
        "agent": agent,
        "actions": list(actions),
        "metadata": metadata or {},
    }


def make_visual_replay(
    *,
    agent: str,
    agent_version: str,
    run_name: str,
    seed: int,
    steps: List[Dict[str, Any]],
    final_summary: Dict[str, Any],
    metadata: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    return {
        "version": 2,
        "format": "tetris-hl-lab.visual_replay",
        "agent": {"name": agent, "version": agent_version, "run_name": run_name},
        "seed": seed,
        "board_size": {"height": BOARD_HEIGHT, "width": BOARD_WIDTH},
        "steps": steps,
        "final_summary": final_summary,
        "metadata": metadata or {},
    }


def make_step_record(
    *,
    step_index: int,
    current_piece: str,
    next_piece: str,
    action_id: int,
    board_before: List[List[int]],
    board_after: List[List[int]],
    score: float,
    lines_cleared: int,
    total_lines: int,
    done: bool,
    reward: float,
    decision_info: Dict[str, Any] | None = None,
    metrics_before: Dict[str, Any] | None = None,
    metrics_after: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    rotation, x = decode_action(action_id)
    record: Dict[str, Any] = {
        "step": step_index,
        "current_piece": current_piece,
        "next_piece": next_piece,
        "action": {"id": action_id, "rotation": rotation, "x": x},
        "board_before": [row[:] for row in board_before],
        "board_after": [row[:] for row in board_after],
        "score": score,
        "reward": reward,
        "lines_cleared": lines_cleared,
        "total_lines": total_lines,
        "done": done,
    }
    if decision_info:
        record["decision_info"] = decision_info
    if metrics_before:
        record["metrics_before"] = metrics_before
    if metrics_after:
        record["metrics_after"] = metrics_after
    return record


def run_replay(replay: Dict[str, Any]) -> Dict[str, Any]:
    env = TetrisEnv()
    env.reset(seed=replay["seed"])
    total_reward = 0.0
    infos: List[Dict[str, Any]] = []
    done = False
    if replay.get("version") == 2:
        actions = [step["action"]["id"] for step in replay["steps"]]
    else:
        actions = replay["actions"]
    for action in actions:
        _, reward, done, info = env.step(action)
        total_reward += reward
        infos.append(info)
        if done:
            break
    return {
        "seed": replay["seed"],
        "steps": env.steps,
        "lines": env.lines_cleared,
        "reward": total_reward,
        "done": done,
        "final_board": env.board,
        "infos": infos,
    }
