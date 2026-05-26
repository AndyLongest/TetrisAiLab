from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Dict, Type

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agents.heuristic_hl import HeuristicHLAgent
from agents.heuristic_hl_hole_avoidance import HeuristicHLAgent as HeuristicHLHoleAvoidanceAgent
from agents.heuristic_hl_seed import HeuristicHLAgent as HeuristicHLSeedAgent
from agents.heuristic_v0 import HeuristicV0Agent
from agents.nn_agent import NNAgent
from agents.random_agent import RandomAgent
from agents.base import normalize_action_result
from analysis.risk_metrics import metrics_dict, risk_score
from tetris_env.env import TetrisEnv
from tetris_env.replay import make_step_record, make_visual_replay, save_replay


AGENTS: Dict[str, Type] = {
    "random": RandomAgent,
    "heuristic_v0": HeuristicV0Agent,
    "heuristic_hl": HeuristicHLAgent,
    "heuristic_hl_seed": HeuristicHLSeedAgent,
    "heuristic_hl_hole_avoidance": HeuristicHLHoleAvoidanceAgent,
    "nn": NNAgent,
}


def _decision_info(agent: Any, explicit: Dict[str, Any] | None) -> Dict[str, Any] | None:
    if explicit is not None:
        return json.loads(json.dumps(explicit))
    info = getattr(agent, "last_decision_info", None)
    if isinstance(info, dict):
        return json.loads(json.dumps(info))
    return None


def call_agent(agent: Any, obs: Dict[str, Any], legal_actions: list[int]) -> tuple[int, Dict[str, Any] | None]:
    try:
        result = agent.act(obs, legal_actions)
    except TypeError:
        result = agent.act(obs)
    return normalize_action_result(result)


def _done_reason(done: bool, last_info: Dict[str, Any], hit_max_steps: bool) -> str:
    if last_info.get("invalid_action"):
        return f"invalid_action:{last_info.get('invalid_reason', 'unknown')}"
    if hit_max_steps and not done:
        return "max_steps"
    if done:
        return "no_legal_actions"
    return "not_done"


def replay_filename(result: Dict[str, Any], episode: int, suffix: str | None = None) -> str:
    score = int(round(result["reward"]))
    label = f"_{suffix}" if suffix else ""
    return (
        f"{result['agent']}_seed{result['seed']}_episode{episode:04d}"
        f"_score{score}_lines{result['lines']}{label}.json"
    )


def build_agent(agent_name: str, seed: int, checkpoint_path: str | None = None) -> Any:
    if agent_name == "nn":
        if not checkpoint_path:
            raise ValueError("--checkpoint is required when --agent nn")
        return NNAgent(checkpoint_path=checkpoint_path)
    return AGENTS[agent_name](seed=seed)


def run_episode(
    agent_name: str,
    episode_seed: int,
    max_steps: int,
    run_name: str | None = None,
    checkpoint_path: str | None = None,
) -> Dict[str, Any]:
    env = TetrisEnv()
    obs = env.reset(seed=episode_seed)
    agent = build_agent(agent_name, episode_seed, checkpoint_path=checkpoint_path)
    agent_version = getattr(agent, "version", "unknown")
    run_name = run_name or f"{agent_name}_seed{episode_seed}"
    actions = []
    replay_steps = []
    total_reward = 0.0
    done = False
    last_info: Dict[str, Any] = {}
    risk_timeline: list[float] = []
    max_height_timeline: list[int] = []
    holes_timeline: list[int] = []
    covered_holes_timeline: list[int] = []
    hole_creation_count = 0
    covered_hole_creation_count = 0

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
        m_before = metrics_dict(board_before)
        m_after = metrics_dict(board_after)

        if m_after["holes"] > m_before["holes"]:
            hole_creation_count += 1
        if m_after["covered_holes"] > m_before["covered_holes"]:
            covered_hole_creation_count += 1

        r = risk_score(board_after)
        risk_timeline.append(r)
        max_height_timeline.append(m_after["max_height"])
        holes_timeline.append(m_after["holes"])
        covered_holes_timeline.append(m_after["covered_holes"])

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
                metrics_before={k: round(v, 2) for k, v in m_before.items()},
                metrics_after={k: round(v, 2) for k, v in m_after.items()},
            )
        )

    hit_max_steps = env.steps >= max_steps and not done
    done_reason = _done_reason(done, last_info, hit_max_steps)

    final_risk = risk_timeline[-1] if risk_timeline else 0.0
    max_risk = max(risk_timeline) if risk_timeline else 0.0
    mean_risk = sum(risk_timeline) / len(risk_timeline) if risk_timeline else 0.0
    risk_auc = sum(risk_timeline)
    max_height_peak = max(max_height_timeline) if max_height_timeline else 0
    holes_peak = max(holes_timeline) if holes_timeline else 0
    covered_holes_peak = max(covered_holes_timeline) if covered_holes_timeline else 0
    worst_step_idx = risk_timeline.index(max_risk) + 1 if risk_timeline else 0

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
            "final_risk": round(final_risk, 2),
            "max_risk": round(max_risk, 2),
            "mean_risk": round(mean_risk, 2),
            "risk_auc": round(risk_auc, 2),
            "max_height_peak": max_height_peak,
            "holes_peak": holes_peak,
            "covered_holes_peak": covered_holes_peak,
            "hole_creation_count": hole_creation_count,
            "covered_hole_creation_count": covered_hole_creation_count,
            "worst_step_by_risk": worst_step_idx,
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
        "final_risk": round(final_risk, 2),
        "max_risk": round(max_risk, 2),
        "mean_risk": round(mean_risk, 2),
        "risk_auc": round(risk_auc, 2),
        "max_height_peak": max_height_peak,
        "holes_peak": holes_peak,
        "covered_holes_peak": covered_holes_peak,
        "hole_creation_count": hole_creation_count,
        "covered_hole_creation_count": covered_hole_creation_count,
        "worst_step_by_risk": worst_step_idx,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--agent", choices=sorted(AGENTS), required=True)
    parser.add_argument("--episodes", type=int, default=20)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--max-steps", type=int, default=500)
    parser.add_argument("--checkpoint", default=None, help="Required when --agent nn.")
    parser.add_argument("--out-dir", default=None)
    parser.add_argument("--save-replay", action="store_true")
    parser.add_argument("--replay-dir", default=None)
    parser.add_argument("--max-replay-episodes", type=int, default=1)
    parser.add_argument("--save-best-replay", action="store_true")
    parser.add_argument("--save-worst-replay", action="store_true")
    args = parser.parse_args()

    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    out_dir = Path(args.out_dir) if args.out_dir else ROOT / "artifacts" / "runs" / f"{timestamp}_{args.agent}_seed{args.seed}"
    out_dir.mkdir(parents=True, exist_ok=True)
    replay_dir = Path(args.replay_dir) if args.replay_dir else ROOT / "artifacts" / "replays" / out_dir.name

    trials = []
    for episode in range(args.episodes):
        episode_seed = args.seed + episode
        result = run_episode(
            args.agent,
            episode_seed,
            args.max_steps,
            run_name=out_dir.name,
            checkpoint_path=args.checkpoint,
        )
        result["episode"] = episode
        result["replay_path"] = None
        if args.save_replay and episode < args.max_replay_episodes:
            replay_path = replay_dir / replay_filename(result, episode)
            save_replay(replay_path, result["replay"])
            result["replay_path"] = str(replay_path.relative_to(ROOT)) if replay_path.is_relative_to(ROOT) else str(replay_path)
        trials.append(result)

    selected = []
    if args.save_best_replay and trials:
        selected.append(("best", max(trials, key=lambda trial: (trial["reward"], trial["lines"], trial["steps"]))))
    if args.save_worst_replay and trials:
        selected.append(("worst", min(trials, key=lambda trial: (trial["reward"], trial["lines"], -trial["steps"]))))
    for suffix, result in selected:
        episode = result["episode"]
        replay_path = replay_dir / replay_filename(result, episode, suffix=suffix)
        save_replay(replay_path, result["replay"])
        result[f"{suffix}_replay_path"] = str(replay_path.relative_to(ROOT)) if replay_path.is_relative_to(ROOT) else str(replay_path)

    trials_path = out_dir / "trials.jsonl"
    with trials_path.open("w", encoding="utf-8") as fh:
        for trial in trials:
            row = {k: v for k, v in trial.items() if k != "replay"}
            fh.write(json.dumps(row, sort_keys=True) + "\n")

    summary = {
        "agent": args.agent,
        "episodes": args.episodes,
        "seed": args.seed,
        "max_steps": args.max_steps,
        "checkpoint": args.checkpoint or "",
        "mean_lines": sum(t["lines"] for t in trials) / len(trials),
        "mean_reward": sum(t["reward"] for t in trials) / len(trials),
        "mean_steps": sum(t["steps"] for t in trials) / len(trials),
        "total_lines": sum(t["lines"] for t in trials),
        "total_reward": sum(t["reward"] for t in trials),
        "mean_final_risk": sum(t.get("final_risk", 0) for t in trials) / len(trials),
        "mean_max_risk": sum(t.get("max_risk", 0) for t in trials) / len(trials),
        "mean_risk_auc": sum(t.get("risk_auc", 0) for t in trials) / len(trials),
        "mean_hole_creation_count": sum(t.get("hole_creation_count", 0) for t in trials) / len(trials),
        "mean_covered_hole_creation_count": sum(t.get("covered_hole_creation_count", 0) for t in trials) / len(trials),
    }
    summary_path = out_dir / "summary.csv"
    with summary_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(summary.keys()))
        writer.writeheader()
        writer.writerow(summary)

    print(json.dumps({"out_dir": str(out_dir), **summary}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
