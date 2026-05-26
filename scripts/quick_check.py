from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def run(command: list[str]) -> None:
    print("+", " ".join(command))
    subprocess.run(command, cwd=ROOT, check=True)


def main() -> None:
    run([sys.executable, "-m", "pytest"])
    for js_path in (
        "visualizer/assets/js/replay_theater.js",
        "visualizer/assets/js/replay_viewer.js",
        "visualizer/assets/js/versus_arena.js",
    ):
        run(["node", "--check", js_path])

    run([
        sys.executable,
        "experiments/run_eval.py",
        "--agent",
        "random",
        "--episodes",
        "1",
        "--seed",
        "0",
        "--max-steps",
        "50",
        "--save-replay",
    ])
    run([
        sys.executable,
        "experiments/compare_one_seed.py",
        "--agents",
        "random",
        "heuristic_v0",
        "heuristic_hl",
        "heuristic_hl_seed",
        "heuristic_hl_hole_avoidance",
        "--seed",
        "7",
        "--max-steps",
        "50",
        "--save-replay",
    ])
    print(json.dumps({"quick_check": "ok"}, indent=2))


if __name__ == "__main__":
    main()
