from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from experiments.run_eval import AGENTS, replay_filename, run_episode
from tetris_env.replay import save_replay


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--agents", nargs="+", choices=sorted(AGENTS), required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--max-steps", type=int, default=500)
    parser.add_argument("--checkpoint", default=None, help="Required if comparing the nn agent.")
    parser.add_argument("--save-replay", action="store_true")
    parser.add_argument("--out-dir", default=None)
    args = parser.parse_args()

    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    out_dir = Path(args.out_dir) if args.out_dir else ROOT / "artifacts" / "runs" / f"{timestamp}_compare_seed{args.seed}"
    out_dir.mkdir(parents=True, exist_ok=True)
    replay_dir = ROOT / "artifacts" / "replays" / out_dir.name

    rows = []
    for agent_name in args.agents:
        result = run_episode(
            agent_name,
            args.seed,
            args.max_steps,
            run_name=out_dir.name,
            checkpoint_path=args.checkpoint,
        )
        row = {
            "agent": agent_name,
            "seed": args.seed,
            "score": result["reward"],
            "lines": result["lines"],
            "pieces_survived": result["steps"],
            "done": result["done"],
            "done_reason": result["done_reason"],
            "replay_path": None,
        }
        if args.save_replay:
            path = replay_dir / replay_filename(result, 0)
            save_replay(path, result["replay"])
            row["replay_path"] = str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path)
        rows.append(row)

    summary_path = out_dir / "comparison_summary.csv"
    with summary_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print(json.dumps({"out_dir": str(out_dir), "summary": rows}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
