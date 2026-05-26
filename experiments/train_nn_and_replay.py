from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import torch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from nn.encoder import ObservationEncoder
from nn.dqn import DQN
from nn.replay_buffer import ReplayBuffer
from nn.trainer import DQNTrainer
from agents.nn_agent import NNAgent
from agents.base import normalize_action_result
from tetris_env.env import TetrisEnv
from tetris_env.replay import make_step_record, make_visual_replay, save_replay


def _sanitize(value: Any) -> Any:
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return 0.0
        return value
    if isinstance(value, dict):
        return {k: _sanitize(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_sanitize(v) for v in value]
    return value


def _decision_info(agent: Any, explicit: dict | None) -> dict | None:
    if explicit is not None:
        return _sanitize(explicit)
    info = getattr(agent, "last_decision_info", None)
    if isinstance(info, dict):
        return _sanitize(info)
    return None


def call_agent(agent: Any, obs: dict, legal_actions: list[int]) -> tuple[int, dict | None]:
    try:
        result = agent.act(obs, legal_actions)
    except TypeError:
        result = agent.act(obs)
    return normalize_action_result(result)


def _done_reason(done: bool, last_info: dict, hit_max_steps: bool) -> str:
    if last_info.get("invalid_action"):
        return f"invalid_action:{last_info.get('invalid_reason', 'unknown')}"
    if hit_max_steps and not done:
        return "max_steps"
    if done:
        return "no_legal_actions"
    return "not_done"


def replay_filename(run_id: str, result: dict, episode: int, suffix: str | None = None) -> str:
    score = int(round(result["reward"]))
    label = f"_{suffix}" if suffix else ""
    return (
        f"{run_id}_seed{result['seed']}_ep{episode:04d}"
        f"_score{score}_lines{result['lines']}{label}.json"
    )


def run_episode(agent_name: str, episode_seed: int, max_steps: int, run_name: str | None = None) -> dict:
    env = TetrisEnv()
    obs = env.reset(seed=episode_seed)

    if agent_name == "nn":
        agent = NNAgent(checkpoint_path=checkpoint_path)
    else:
        from agents.random_agent import RandomAgent
        agent = RandomAgent(seed=episode_seed)

    agent_version = getattr(agent, "version", "unknown")
    run_name = run_name or f"{agent_name}_seed{episode_seed}"
    actions = []
    replay_steps = []
    total_reward = 0.0
    done = False
    last_info: dict = {}

    while not done and env.steps < max_steps:
        board_before = [row[:] for row in obs["board"]]
        current_piece = obs["current_piece"]
        next_piece = obs["next_piece"]
        action, explicit_decision_info = call_agent(agent, obs, obs["legal_actions"])
        decision_info = _decision_info(agent, explicit_decision_info)
        actions.append(action)
        obs, reward, done, last_info = env.step(action)
        total_reward += reward
        board_after = obs["board"]

        replay_steps.append(
            make_step_record(
                step_index=env.steps,
                current_piece=current_piece,
                next_piece=next_piece,
                action_id=action,
                board_before=board_before,
                board_after=board_after,
                score=total_reward,
                lines_cleared=last_info.get("lines_cleared", 0),
                total_lines=env.lines_cleared,
                done=done,
                reward=reward,
                decision_info=decision_info,
                metrics_before={},
                metrics_after={},
            )
        )

    hit_max_steps = env.steps >= max_steps and not done
    done_reason = _done_reason(done, last_info, hit_max_steps)

    replay = make_visual_replay(
        seed=episode_seed,
        agent=agent_name,
        agent_version=agent_version,
        run_name=run_name,
        steps=replay_steps,
        final_summary={
            "score": total_reward,
            "lines": env.lines_cleared,
            "pieces": env.steps,
            "done": done,
            "done_reason": done_reason,
        },
        metadata={"max_steps": max_steps},
    )
    return {
        "agent": agent_name,
        "seed": episode_seed,
        "steps": env.steps,
        "lines": env.lines_cleared,
        "reward": total_reward,
        "done": done,
        "done_reason": done_reason,
        "actions": actions,
        "last_info": last_info,
        "replay": replay,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", type=str, default=None, help="Run identifier (auto-generated if not set)")
    parser.add_argument("--total-steps", type=int, default=50000)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--eval-episodes", type=int, default=8)
    parser.add_argument("--max-steps", type=int, default=500)
    parser.add_argument("--save-replay", action="store_true")
    parser.add_argument("--device", type=str, default="cpu")
    parser.add_argument("--lr", type=float, default=1e-4, help="Peak learning rate")
    parser.add_argument("--lr-schedule", choices=["cosine", "none"], default="cosine")
    parser.add_argument("--warmup-steps", type=int, default=2000, help="LR warmup steps (0 to disable)")
    parser.add_argument("--min-lr", type=float, default=1e-5, help="Minimum LR after cosine decay")
    parser.add_argument("--buffer-size", type=int, default=10000, help="Replay buffer capacity")
    parser.add_argument("--checkpoint-freq", type=int, default=0, help="Save numbered checkpoints every N environment steps.")
    parser.add_argument("--eval-only", action="store_true", help="Skip training, evaluate existing checkpoint")
    args = parser.parse_args()

    if args.run_id is None:
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        args.run_id = f"nn_dqn_{timestamp}_seed{args.seed}"

    out_dir = ROOT / "artifacts" / "nn_runs" / args.run_id
    out_dir.mkdir(parents=True, exist_ok=True)

    config = {
        "run_id": args.run_id,
        "total_steps": args.total_steps,
        "seed": args.seed,
        "eval_episodes": args.eval_episodes,
        "max_steps": args.max_steps,
        "device": args.device,
        "lr": args.lr,
        "lr_schedule": args.lr_schedule,
        "warmup_steps": args.warmup_steps,
        "min_lr": args.min_lr,
        "buffer_size": args.buffer_size,
        "checkpoint_freq": args.checkpoint_freq,
    }
    if not args.eval_only:
        with open(out_dir / "config.json", "w") as f:
            json.dump(config, f, indent=2)

    device = args.device
    global checkpoint_path

    if args.eval_only:
        checkpoint_path = out_dir / "checkpoints" / "best.pt"
        if not checkpoint_path.exists():
            raise SystemExit(f"Checkpoint not found: {checkpoint_path}")
        print(f"Eval-only mode. Loading: {checkpoint_path}")
    else:
        print(f"Training NN baseline: {args.run_id}")
        print(f"Output directory: {out_dir}")
        print(f"Total steps: {args.total_steps}")
        print(f"Device: {args.device}" + (" (available)" if torch.cuda.is_available() else " (not available)"))
        print(f"LR: {args.lr} (schedule: {args.lr_schedule}, warmup: {args.warmup_steps}, min: {args.min_lr})")

        encoder = ObservationEncoder(device=device)
        model = DQN(obs_dim=encoder.get_encoded_shape(), action_dim=40)
        buffer = ReplayBuffer(capacity=args.buffer_size)
        trainer = DQNTrainer(encoder, model, buffer, device=device, lr=args.lr)

        checkpoint_path = out_dir / "checkpoints" / "best.pt"

        metrics = trainer.train(
            total_steps=args.total_steps,
            eval_freq=1000,
            eval_episodes=args.eval_episodes,
            save_dir=out_dir,
            lr_schedule=args.lr_schedule,
            warmup_steps=args.warmup_steps,
            min_lr=args.min_lr,
            checkpoint_freq=args.checkpoint_freq,
        )

        best_path = out_dir / "checkpoints" / "best.pt"
        latest_path = out_dir / "checkpoints" / "latest.pt"
        if latest_path.exists() and not best_path.exists():
            trainer.save_checkpoint(best_path)

        print(f"\nTraining completed. Evaluating best model: {checkpoint_path}")

    print(f"\nEvaluating: {checkpoint_path}")

    trials = []
    replay_dir = out_dir / "replays"
    replay_dir.mkdir(parents=True, exist_ok=True)

    for episode in range(args.eval_episodes):
        episode_seed = args.seed + episode
        result = run_episode("nn", episode_seed, args.max_steps, run_name=args.run_id)
        result["episode"] = episode
        result["replay_path"] = None

        if args.save_replay:
            replay_path = replay_dir / replay_filename(args.run_id, result, episode)
            save_replay(replay_path, result["replay"])
            result["replay_path"] = str(replay_path.relative_to(ROOT)) if replay_path.is_relative_to(ROOT) else str(replay_path)

        trials.append(result)

    trials_path = out_dir / "eval_trials.jsonl"
    with trials_path.open("w", encoding="utf-8") as fh:
        for trial in trials:
            row = {k: v for k, v in trial.items() if k != "replay"}
            fh.write(json.dumps(row, sort_keys=True) + "\n")

    summary = {
        "agent": "nn",
        "checkpoint": str(checkpoint_path.relative_to(ROOT)) if checkpoint_path.is_relative_to(ROOT) else str(checkpoint_path),
        "episodes": args.eval_episodes,
        "seed": args.seed,
        "max_steps": args.max_steps,
        "mean_lines": sum(t["lines"] for t in trials) / len(trials),
        "mean_reward": sum(t["reward"] for t in trials) / len(trials),
        "mean_steps": sum(t["steps"] for t in trials) / len(trials),
        "total_lines": sum(t["lines"] for t in trials),
        "total_reward": sum(t["reward"] for t in trials),
    }

    summary_path = out_dir / "eval_summary.csv"
    with summary_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(summary.keys()))
        writer.writeheader()
        writer.writerow(summary)

    print(f"\n{'='*60}")
    print(f"Evaluation Results:")
    print(f"{'='*60}")
    print(f"Mean Reward: {summary['mean_reward']:.2f}")
    print(f"Mean Lines:  {summary['mean_lines']:.1f}")
    print(f"Mean Steps:  {summary['mean_steps']:.1f}")
    print(f"{'='*60}")

    if args.save_replay and trials:
        print(f"\nReplay files saved to: {replay_dir}")
        print(f"View: python visualizer/open_replay_viewer.py {replay_dir / replay_filename(args.run_id, trials[0], 0)}")

    with open(out_dir / "README.md", "w") as f:
        f.write(f"# NN Baseline Run: {args.run_id}\n\n")
        f.write(f"## Configuration\n\n")
        f.write(f"```json\n{json.dumps(config, indent=2)}\n```\n\n")
        f.write(f"## Results\n\n")
        f.write(f"- Mean Reward: {summary['mean_reward']:.2f}\n")
        f.write(f"- Mean Lines: {summary['mean_lines']:.1f}\n")
        f.write(f"- Mean Steps: {summary['mean_steps']:.1f}\n\n")
        f.write(f"## Files\n\n")
        f.write(f"- `config.json`: Training configuration\n")
        f.write(f"- `train_metrics.jsonl`: Training metrics\n")
        f.write(f"- `eval_summary.csv`: Evaluation summary\n")
        f.write(f"- `eval_trials.jsonl`: Per-episode trial results\n")
        f.write(f"- `checkpoints/best.pt`: Best model checkpoint\n")
        f.write(f"- `checkpoints/latest.pt`: Latest model checkpoint\n")
        if args.checkpoint_freq:
            f.write(f"- `checkpoints/step_*.pt`: Trajectory checkpoints\n")
        if args.save_replay:
            f.write(f"- `replays/`: Evaluation replay files\n")
        f.write(f"\n## View Replays\n\n")
        f.write(f"```bash\n")
        f.write(f"python visualizer/open_replay_viewer.py artifacts/nn_runs/{args.run_id}/replays/{args.run_id}_seed0_ep0000_score*_lines*.json\n")
        f.write(f"```\n")


if __name__ == "__main__":
    main()
