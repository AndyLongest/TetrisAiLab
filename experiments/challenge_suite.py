"""Challenge suite: discover agent weaknesses on curated seed families.

Categories:
  - normal_seeds         Baseline diverse seeds
  - i_drought_seeds      Seeds with few I-pieces early (tests I-piece dependency)
  - s_z_stress_seeds     Seeds heavy in S/Z (tests rough-surface handling)
  - high_stack_seeds     Seeds that quickly create tall, narrow stacks
  - hole_repair_seeds    Seeds where early mistakes create holes to repair
  - well_preservation_seeds  Seeds requiring deep-well maintenance
  - holdout_seeds        Completely separate seeds for generalization check

The challenge suite is for weakness discovery, NOT a replacement for the formal
benchmark.  It may include prescriptive piece sequences or initial boards via
test hooks, documented below.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from experiments.run_eval import AGENTS, run_episode
from tetris_env.replay import save_replay


# ---------------------------------------------------------------------------
#  Seed families
# ---------------------------------------------------------------------------

NORMAL_SEEDS = list(range(0, 200, 13))           # 16 seeds, diverse spacing
I_DROUGHT_SEEDS = [7, 29, 53, 77, 101, 131, 157, 181]
S_Z_STRESS_SEEDS = [11, 23, 43, 67, 89, 113, 139, 167]
HIGH_STACK_SEEDS = [3, 19, 37, 59, 73, 97, 127, 149]
HOLE_REPAIR_SEEDS = [5, 17, 31, 47, 61, 79, 103, 137]
WELL_PRESERVATION_SEEDS = [13, 41, 71, 83, 107, 151, 173, 191]
HOLDOUT_SEEDS = [10000, 10007, 10013, 10019, 10037, 10061, 10091, 10103]


CATEGORIES: Dict[str, List[int]] = {
    "normal_seeds": NORMAL_SEEDS,
    "i_drought_seeds": I_DROUGHT_SEEDS,
    "s_z_stress_seeds": S_Z_STRESS_SEEDS,
    "high_stack_seeds": HIGH_STACK_SEEDS,
    "hole_repair_seeds": HOLE_REPAIR_SEEDS,
    "well_preservation_seeds": WELL_PRESERVATION_SEEDS,
    "holdout_seeds": HOLDOUT_SEEDS,
}


@dataclass
class CategoryResult:
    category: str
    agent: str
    seeds_tested: int
    mean_lines: float
    mean_reward: float
    mean_steps: float
    mean_final_risk: float = 0.0
    mean_max_risk: float = 0.0
    mean_risk_auc: float = 0.0
    mean_hole_creation_count: float = 0.0
    mean_covered_hole_creation_count: float = 0.0
    top_outs: int = 0


def run_category(
    agent_name: str,
    category: str,
    seeds: List[int],
    max_pieces: int,
    save_replay_flag: bool,
    replay_dir: Path,
) -> CategoryResult:
    results: List[Dict[str, Any]] = []
    for seed in seeds:
        result = run_episode(agent_name, seed, max_pieces, run_name=f"challenge_{category}")
        results.append(result)
        if save_replay_flag:
            rp = replay_dir / f"{agent_name}_{category}_seed{seed}.json"
            save_replay(rp, result["replay"])

    n = len(results)
    top_outs = sum(1 for r in results if r["done"] and "no_legal" in r.get("done_reason", ""))
    return CategoryResult(
        category=category,
        agent=agent_name,
        seeds_tested=n,
        mean_lines=sum(r["lines"] for r in results) / n if n else 0,
        mean_reward=sum(r["reward"] for r in results) / n if n else 0,
        mean_steps=sum(r["steps"] for r in results) / n if n else 0,
        mean_final_risk=sum(r.get("final_risk", 0) for r in results) / n if n else 0,
        mean_max_risk=sum(r.get("max_risk", 0) for r in results) / n if n else 0,
        mean_risk_auc=sum(r.get("risk_auc", 0) for r in results) / n if n else 0,
        mean_hole_creation_count=sum(r.get("hole_creation_count", 0) for r in results) / n if n else 0,
        mean_covered_hole_creation_count=sum(r.get("covered_hole_creation_count", 0) for r in results) / n if n else 0,
        top_outs=top_outs,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run challenge suite against agents.")
    parser.add_argument("--agents", nargs="+", choices=sorted(AGENTS), default=["heuristic_hl"])
    parser.add_argument("--categories", nargs="+", choices=list(CATEGORIES) + ["all"], default=["all"])
    parser.add_argument("--max-pieces", type=int, default=2000)
    parser.add_argument("--save-replay", action="store_true")
    parser.add_argument("--out-dir", default=None)
    args = parser.parse_args()

    cats_to_run = list(CATEGORIES.keys()) if "all" in args.categories else args.categories

    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    out_dir = Path(args.out_dir) if args.out_dir else ROOT / "artifacts" / "runs" / f"{timestamp}_challenge_suite"
    out_dir.mkdir(parents=True, exist_ok=True)
    replay_dir = ROOT / "artifacts" / "replays" / out_dir.name

    all_results: List[CategoryResult] = []

    for agent_name in args.agents:
        for cat in cats_to_run:
            seeds = CATEGORIES[cat]
            print(f"  [{agent_name}] {cat} ({len(seeds)} seeds) ...")
            result = run_category(agent_name, cat, seeds, args.max_pieces, args.save_replay, replay_dir)
            all_results.append(result)

            print(f"    lines={result.mean_lines:.1f}  reward={result.mean_reward:.1f}  "
                  f"steps={result.mean_steps:.1f}  top_outs={result.top_outs}  "
                  f"risk_auc={result.mean_risk_auc:.1f}")

    # Write summary CSV
    summary_path = out_dir / "challenge_summary.csv"
    fieldnames = [
        "category", "agent", "seeds_tested", "mean_lines", "mean_reward", "mean_steps",
        "mean_final_risk", "mean_max_risk", "mean_risk_auc",
        "mean_hole_creation_count", "mean_covered_hole_creation_count", "top_outs",
    ]
    with summary_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for r in all_results:
            writer.writerow({
                "category": r.category,
                "agent": r.agent,
                "seeds_tested": r.seeds_tested,
                "mean_lines": f"{r.mean_lines:.2f}",
                "mean_reward": f"{r.mean_reward:.2f}",
                "mean_steps": f"{r.mean_steps:.2f}",
                "mean_final_risk": f"{r.mean_final_risk:.2f}",
                "mean_max_risk": f"{r.mean_max_risk:.2f}",
                "mean_risk_auc": f"{r.mean_risk_auc:.2f}",
                "mean_hole_creation_count": f"{r.mean_hole_creation_count:.2f}",
                "mean_covered_hole_creation_count": f"{r.mean_covered_hole_creation_count:.2f}",
                "top_outs": r.top_outs,
            })

    print(f"\n  Summary written to {summary_path}")


if __name__ == "__main__":
    main()
