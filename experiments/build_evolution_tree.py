from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from experiments.run_eval import replay_filename, run_episode
from experiments.train_nn_and_replay import main as train_nn_main
from tetris_env.replay import save_replay


def repo_path(path: Path) -> str:
    return str(path.relative_to(ROOT)).replace("\\", "/")


def write_visual_replay(agent: str, seed: int, max_steps: int, out_dir: Path, label: str, checkpoint: Path | None = None) -> dict[str, Any]:
    result = run_episode(
        agent,
        seed,
        max_steps,
        run_name=label,
        checkpoint_path=str(checkpoint) if checkpoint else None,
    )
    replay_path = out_dir / replay_filename(result, 0)
    save_replay(replay_path, result["replay"])
    return {
        "label": label,
        "path": replay_path,
        "result": result,
    }


def train_nn_trajectory(args: argparse.Namespace, replay_dir: Path) -> list[dict[str, Any]]:
    if args.skip_nn:
        return []

    run_id = args.nn_run_id
    train_args = [
        "train_nn_and_replay.py",
        "--run-id",
        run_id,
        "--total-steps",
        str(args.nn_total_steps),
        "--seed",
        str(args.seed),
        "--eval-episodes",
        "1",
        "--max-steps",
        str(args.max_steps),
        "--device",
        args.device,
        "--buffer-size",
        str(args.buffer_size),
        "--checkpoint-freq",
        str(args.nn_checkpoint_freq),
    ]
    old_argv = sys.argv[:]
    try:
        sys.argv = train_args
        train_nn_main()
    finally:
        sys.argv = old_argv

    run_dir = ROOT / "artifacts" / "nn_runs" / run_id
    checkpoints = sorted((run_dir / "checkpoints").glob("step_*.pt"))
    nodes: list[dict[str, Any]] = []
    nn_replay_dir = replay_dir / "nn"
    nn_replay_dir.mkdir(parents=True, exist_ok=True)
    for checkpoint in checkpoints:
        step_text = checkpoint.stem.removeprefix("step_")
        step = int(step_text)
        item = write_visual_replay("nn", args.seed, args.max_steps, nn_replay_dir, f"nn_step_{step_text}", checkpoint)
        nodes.append(
            {
                "id": f"nn_step_{step_text}",
                "label": f"{step:,} steps",
                "training_step": step,
                "replay": repo_path(item["path"]),
                "checkpoint": repo_path(checkpoint),
            }
        )
    return nodes


def scan_branch(branch_id: str, branch_dir: Path) -> list[dict[str, Any]]:
    if not branch_dir.exists():
        return []
    nodes = []
    for replay_path in sorted(branch_dir.glob("*.json")):
        if replay_path.name == "evolution_tree.json":
            continue
        cycle = None
        for token in replay_path.stem.replace("-", "_").split("_"):
            if token.isdigit():
                cycle = int(token)
                break
        node_id = replay_path.stem
        nodes.append(
            {
                "id": node_id,
                "label": f"Cycle {cycle:03d}" if cycle is not None else replay_path.stem,
                **({"cycle": cycle} if cycle is not None else {}),
                "replay": repo_path(replay_path),
            }
        )
    return nodes


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=20)
    parser.add_argument("--max-steps", type=int, default=250)
    parser.add_argument("--clean", action="store_true")
    parser.add_argument("--skip-nn", action="store_true")
    parser.add_argument("--nn-run-id", default="evolution_nn")
    parser.add_argument("--nn-total-steps", type=int, default=50000)
    parser.add_argument("--nn-checkpoint-freq", type=int, default=10000)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--buffer-size", type=int, default=10000)
    args = parser.parse_args()

    evolution_dir = ROOT / "artifacts" / "replays" / "evolution"
    if args.clean and evolution_dir.exists():
        shutil.rmtree(evolution_dir)
    evolution_dir.mkdir(parents=True, exist_ok=True)

    root_item = write_visual_replay("random", args.seed, args.max_steps, evolution_dir / "root", "random_root")
    nn_nodes = train_nn_trajectory(args, evolution_dir)
    deepseek_nodes = scan_branch("deepseek_hl", evolution_dir / "deepseek_hl")
    glm_nodes = scan_branch("glm4_7_hl", evolution_dir / "glm4_7_hl")

    manifest = {
        "version": 1,
        "title": "Tetris Policy Evolution",
        "seed": args.seed,
        "auto_advance_seconds": 30,
        "root": {
            "id": "random_seed",
            "label": "Random",
            "agent": "random",
            "replay": repo_path(root_item["path"]),
        },
        "branches": [
            {"id": "nn", "label": "NN", "nodes": nn_nodes},
            {"id": "deepseek_hl", "label": "deepseek_hl", "nodes": deepseek_nodes},
            {"id": "glm4_7_hl", "label": "GLM4.7", "nodes": glm_nodes},
        ],
    }
    manifest_path = evolution_dir / "evolution_tree.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {manifest_path}")
    print(f"Open with: python visualizer/open_evolution_tree.py {repo_path(manifest_path)}")


if __name__ == "__main__":
    main()
