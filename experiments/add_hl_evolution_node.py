from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from experiments.run_eval import replay_filename, run_episode
from tetris_env.replay import save_replay


def next_cycle(branch_dir: Path) -> int:
    cycles = []
    for path in branch_dir.glob("*.json"):
        match = re.search(r"cycle_(\d+)", path.stem)
        if match:
            cycles.append(int(match.group(1)))
    return max(cycles, default=0) + 1


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--branch", required=True, help="Evolution branch id, e.g. deepseek_hl or glm4_7_hl.")
    parser.add_argument("--cycle", type=int, default=None)
    parser.add_argument("--seed", type=int, default=20)
    parser.add_argument("--max-steps", type=int, default=250)
    args = parser.parse_args()

    branch_dir = ROOT / "artifacts" / "replays" / "evolution" / args.branch
    branch_dir.mkdir(parents=True, exist_ok=True)
    cycle = args.cycle or next_cycle(branch_dir)

    result = run_episode(
        "heuristic_hl",
        args.seed,
        args.max_steps,
        run_name=f"{args.branch}_cycle_{cycle:03d}",
    )
    replay_path = branch_dir / replay_filename(result, 0, suffix=f"cycle_{cycle:03d}")
    save_replay(replay_path, result["replay"])
    print(f"Wrote {replay_path}")


if __name__ == "__main__":
    main()
