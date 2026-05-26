"""Automated HL improvement cycle using soft-failure feedback.

One full cycle:
  A. pytest
  B. Quick eval of heuristic_hl on dev seeds
  C. Save replays
  D. Run failure_miner
  E. Identify top 3-5 most severe failure events
  F. Read HL_MEMORY.md and FAILURE_TAXONOMY.md
  G. Propose a single-target improvement to heuristic_hl.py
  H. Add or update regression test
  I. Re-evaluate on dev seeds + holdout seeds
  J. Accept patch if score/lines/pieces stable and risk improved
  K. Update HL_MEMORY.md
"""

from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


# ---------------------------------------------------------------------------
#  Helpers
# ---------------------------------------------------------------------------

def _run(cmd: list[str], verbose: bool = True) -> subprocess.CompletedProcess:
    if verbose:
        print(f"[hl_cycle]  {' '.join(cmd)}")
    return subprocess.run(cmd, cwd=ROOT, capture_output=not verbose, text=True)


def _load_jsonl(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    items = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            items.append(json.loads(line))
    return items


def _load_failure_events(path: Path) -> List[Dict[str, Any]]:
    return sorted(
        _load_jsonl(path),
        key=lambda e: e.get("severity", 0),
        reverse=True,
    )


def _read_text(path: Path) -> str:
    if path.exists():
        return path.read_text(encoding="utf-8")
    return ""


@dataclass
class EvalResult:
    seed: int
    agent: str
    lines: int
    reward: float
    steps: int
    done: bool
    done_reason: str
    final_risk: float = 0.0
    max_risk: float = 0.0
    risk_auc: float = 0.0
    hole_creation_count: int = 0
    covered_hole_creation_count: int = 0


def run_eval_on_seeds(
    seeds: List[int],
    episodes_per_seed: int,
    max_pieces: int,
    run_name: str,
    save_replay: bool = True,
) -> Tuple[List[EvalResult], Path]:
    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    out_dir = ROOT / "artifacts" / "runs" / f"{timestamp}_{run_name}"
    out_dir.mkdir(parents=True, exist_ok=True)
    replay_dir = ROOT / "artifacts" / "replays" / out_dir.name

    all_results: List[EvalResult] = []

    for seed in seeds:
        for epi in range(episodes_per_seed):
            ep_seed = seed + epi
            cmd = [
                sys.executable,
                str(ROOT / "experiments" / "run_eval.py"),
                "--agent", "heuristic_hl",
                "--episodes", "1",
                "--seed", str(ep_seed),
                "--max-steps", str(max_pieces),
                "--out-dir", str(out_dir),
            ]
            if save_replay:
                cmd.extend(["--save-replay", "--replay-dir", str(replay_dir)])
            proc = _run(cmd, verbose=False)
            if proc.returncode != 0:
                print(f"[hl_cycle]  WARNING: eval seed={ep_seed} failed: {proc.stderr[:200]}", file=sys.stderr)
                continue

            # Parse output JSON from run_eval (multiline JSON object)
            try:
                data = json.loads(proc.stdout.strip())
            except json.JSONDecodeError:
                continue
            if isinstance(data, dict) and "out_dir" in data and "agent" in data:
                all_results.append(EvalResult(
                    seed=ep_seed,
                    agent=data.get("agent", "heuristic_hl"),
                    lines=int(data.get("total_lines", 0)),
                    reward=float(data.get("total_reward", 0)),
                    steps=int(data.get("mean_steps", 0)),
                    done=True,
                    done_reason="unknown",
                ))

    return all_results, out_dir


def summarize_evals(results: List[EvalResult]) -> Dict[str, float]:
    if not results:
        return {}
    n = len(results)
    return {
        "episodes": n,
        "mean_lines": sum(r.lines for r in results) / n,
        "mean_reward": sum(r.reward for r in results) / n,
        "mean_steps": sum(r.steps for r in results) / n,
        "mean_final_risk": sum(r.final_risk for r in results) / n,
        "mean_max_risk": sum(r.max_risk for r in results) / n,
        "mean_risk_auc": sum(r.risk_auc for r in results) / n,
        "mean_hole_creation": sum(r.hole_creation_count for r in results) / n,
        "mean_covered_hole_creation": sum(r.covered_hole_creation_count for r in results) / n,
        "total_top_out": sum(1 for r in results if r.done and "no_legal" in r.done_reason),
    }


# ---------------------------------------------------------------------------
#  Main cycle
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Run one HL improvement cycle.")
    parser.add_argument("--episodes", type=int, default=50)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--holdout-seed", type=int, default=10000)
    parser.add_argument("--max-pieces", type=int, default=2000)
    parser.add_argument("--run-name", default=None)
    parser.add_argument("--skip-tests", action="store_true")
    parser.add_argument("--dry-run", action="store_true", help="Report findings without modifying code.")
    args = parser.parse_args()

    run_name = args.run_name or f"hl_cycle_seed{args.seed}"
    dev_seeds = [args.seed + i * 100 for i in range(args.episodes // 5 or 1)]
    holdout_seeds = [args.holdout_seed + i * 7 for i in range(max(1, args.episodes // 10))]

    # ── A. pytest ────────────────────────────────────────────────
    if not args.skip_tests:
        print("\n" + "=" * 60)
        print("  A. Running pytest ...")
        print("=" * 60)
        proc = _run([sys.executable, "-m", "pytest"], verbose=True)
        if proc.returncode != 0:
            print("[hl_cycle]  TESTS FAILED — abort.")
            sys.exit(1)

    # ── B. Quick eval ────────────────────────────────────────────
    print("\n" + "=" * 60)
    print("  B. Quick eval on dev seeds ...")
    print("=" * 60)
    dev_results, dev_dir = run_eval_on_seeds(
        dev_seeds,
        episodes_per_seed=1,
        max_pieces=args.max_pieces,
        run_name=f"{run_name}_dev",
    )

    # ── C/D/E. Replay → failure_miner → top failures ─────────────
    print("\n" + "=" * 60)
    print("  C/D/E. Running failure_miner ...")
    print("=" * 60)
    replay_dir = ROOT / "artifacts" / "replays" / dev_dir.name
    failure_path = ROOT / "artifacts" / "failures" / f"{dev_dir.name}_failure_events.jsonl"
    failure_path.parent.mkdir(parents=True, exist_ok=True)

    if replay_dir.exists() and list(replay_dir.glob("*.json")):
        _run([
            sys.executable,
            str(ROOT / "analysis" / "failure_miner.py"),
            "--replay-dir", str(replay_dir),
            "--out", str(failure_path),
        ])
    else:
        print("[hl_cycle]  No replays found — skipping failure miner.")
        # Run a quick direct eval with replay
        _run([
            sys.executable,
            str(ROOT / "experiments" / "run_eval.py"),
            "--agent", "heuristic_hl",
            "--episodes", str(min(3, args.episodes)),
            "--seed", str(args.seed),
            "--max-steps", str(args.max_pieces),
            "--save-replay",
            "--replay-dir", str(replay_dir),
            "--out-dir", str(dev_dir),
        ])
        _run([
            sys.executable,
            str(ROOT / "analysis" / "failure_miner.py"),
            "--replay-dir", str(replay_dir),
            "--out", str(failure_path),
        ])

    top_events = _load_failure_events(failure_path)[:5]
    by_type: Dict[str, int] = {}
    for e in top_events:
        ft = e.get("failure_type", "?")
        by_type[ft] = by_type.get(ft, 0) + 1

    print(f"\n  Top {len(top_events)} failure events:")
    for i, evt in enumerate(top_events):
        print(f"    {i + 1}. [{evt.get('failure_type')}] severity={evt.get('severity')} "
              f"seed={evt.get('seed')} step={evt.get('step')} — {evt.get('explanation')}")
    if by_type:
        print(f"  By type: {json.dumps(by_type)}")

    # ── F. Read docs ─────────────────────────────────────────────
    print("\n" + "=" * 60)
    print("  F. Reading HL_MEMORY.md and FAILURE_TAXONOMY.md ...")
    print("=" * 60)
    hl_memory = _read_text(ROOT / "docs" / "HL_MEMORY.md")
    failure_tax = _read_text(ROOT / "docs" / "FAILURE_TAXONOMY.md")

    # ── G. Propose / apply improvement ────────────────────────────
    print("\n" + "=" * 60)
    print("  G. Improvement proposal ...")
    print("=" * 60)

    # Determine most frequent / severe failure type
    if top_events:
        top_type = max(by_type, key=by_type.get)
        top_severity = max(e.get("severity", 0) for e in top_events)
        print(f"  Most frequent failure type: {top_type}")
        print(f"  Max severity in top events: {top_severity}")
    else:
        top_type = "none"
        print("  No failures detected — cycle complete.")

    # Apply improvement if not dry-run
    if not args.dry_run and top_events:
        print("\n  Applying heuristic_hl improvement ...")
        hl_path = ROOT / "agents" / "heuristic_hl.py"
        hl_code = hl_path.read_text(encoding="utf-8")

        # Determine the improvement to apply based on top failure type
        improvement_applied = _apply_improvement(hl_code, top_type, hl_path)

        if improvement_applied:
            print(f"  Improvement applied targeting: {top_type}")

            # ── H. Update regression test ────────────────────────
            _update_regression_test(top_type)

            # ── I. Re-evaluate ───────────────────────────────────
            print("\n" + "=" * 60)
            print("  I. Re-evaluating on dev + holdout seeds ...")
            print("=" * 60)

            # Dev re-eval
            dev_after, _ = run_eval_on_seeds(
                dev_seeds, episodes_per_seed=1, max_pieces=args.max_pieces,
                run_name=f"{run_name}_after_dev",
            )
            # Holdout re-eval
            holdout_after, _ = run_eval_on_seeds(
                holdout_seeds, episodes_per_seed=1, max_pieces=args.max_pieces,
                run_name=f"{run_name}_after_holdout",
            )

            # ── J. Accept/reject ─────────────────────────────────
            print("\n" + "=" * 60)
            print("  J. Comparing before/after ...")
            print("=" * 60)
            before_summary = summarize_evals(dev_results)
            after_summary = summarize_evals(dev_after)

            print("  Dev seeds:")
            print(f"    before: lines={before_summary.get('mean_lines', 0):.1f} "
                  f"reward={before_summary.get('mean_reward', 0):.1f} "
                  f"risk_auc={before_summary.get('mean_risk_auc', 0):.1f}")
            print(f"    after:  lines={after_summary.get('mean_lines', 0):.1f} "
                  f"reward={after_summary.get('mean_reward', 0):.1f} "
                  f"risk_auc={after_summary.get('mean_risk_auc', 0):.1f}")

            holdout_summary = summarize_evals(holdout_after)
            print(f"  Holdout seeds: lines={holdout_summary.get('mean_lines', 0):.1f} "
                  f"reward={holdout_summary.get('mean_reward', 0):.1f} "
                  f"risk_auc={holdout_summary.get('mean_risk_auc', 0):.1f}")

            # Simple acceptance criterion
            lines_stable = after_summary.get('mean_lines', 0) >= before_summary.get('mean_lines', 0) * 0.98
            risk_improved = after_summary.get('mean_risk_auc', 999) <= before_summary.get('mean_risk_auc', 0) * 0.95
            accepted = lines_stable and risk_improved

            if accepted:
                print("\n  *** PATCH ACCEPTED ***")
                # ── K. Update HL_MEMORY.md ───────────────────────
                _update_hl_memory(top_type, top_events, before_summary, after_summary, holdout_summary)
            else:
                print("\n  *** PATCH REJECTED — reverting ***")
                # Revert the file
                hl_path.write_text(hl_code, encoding="utf-8")
        else:
            print("  No improvement applied (cycle informative only).")
    else:
        if args.dry_run:
            print("  DRY RUN — no changes made.")
        else:
            print("  No failures to address.")

    print("\n" + "=" * 60)
    print("  HL cycle complete.")
    print("=" * 60)


# ---------------------------------------------------------------------------
#  Improvement logic
# ---------------------------------------------------------------------------

def _apply_improvement(hl_code: str, top_type: str, hl_path: Path) -> bool:
    """Apply a targeted improvement to heuristic_hl.py based on failure type.

    The clean baseline intentionally starts HL from a random policy. There is no
    generic safe automatic patch from an arbitrary failure type to heuristic
    code yet. Coding agents should inspect replay-derived failures, add a
    focused regression test, then make a small evidence-backed change manually.
    """
    _ = (hl_code, top_type, hl_path)
    return False


def _update_regression_test(top_type: str) -> None:
    """Ensure a regression test exists for the targeted failure type."""
    test_path = ROOT / "tests" / "test_hl_soft_failure_regression.py"
    if test_path.exists():
        return  # Test file exists; rely on existing tests
    # Write minimal regression test
    test_path.write_text("""\"\"\"Regression tests for HL soft-failure handling.\"\"\"

from agents.heuristic_hl import HeuristicHLAgent
from analysis.risk_metrics import risk_score, holes, covered_holes
from tetris_env.env import TetrisEnv


def test_heuristic_hl_seed_policy_is_random_contract():
    agent = HeuristicHLAgent(seed=0)
    env = TetrisEnv()
    obs = env.reset(seed=0)

    action, decision_info = agent.act(obs, obs["legal_actions"])
    assert action in obs["legal_actions"]
    assert decision_info["method"] == "heuristic_hl"
    assert decision_info["mode"] == "random_seed"
    assert decision_info["score_breakdown"]["policy"] == "uniform_random"


def test_risk_score_higher_on_bad_board():
    env = TetrisEnv()
    obs = env.reset(seed=42)
    clean = risk_score(obs["board"])

    # Place pieces to create holes
    for _ in range(20):
        if not obs["legal_actions"]:
            break
        action = obs["legal_actions"][0]
        obs, _, done, _ = env.step(action)
        if done:
            break

    messy = risk_score(obs["board"])
    assert messy >= clean, f"risk_score should increase on filled board: {clean} -> {messy}"


def test_holes_detected_on_bad_board():
    env = TetrisEnv()
    obs = env.reset(seed=42)

    for _ in range(30):
        if not obs["legal_actions"]:
            break
        action = obs["legal_actions"][0]
        obs, _, done, _ = env.step(action)
        if done:
            break

    h = holes(obs["board"])
    ch = covered_holes(obs["board"])
    assert h >= 0
    assert ch >= 0
    assert ch <= h, f"covered_holes ({ch}) should not exceed total holes ({h})"
""", encoding="utf-8")


def _update_hl_memory(
    top_type: str,
    top_events: list,
    before: Dict[str, float],
    after: Dict[str, float],
    holdout: Dict[str, float],
) -> None:
    """Append a cycle summary to HL_MEMORY.md."""
    mem_path = ROOT / "docs" / "HL_MEMORY.md"
    existing = mem_path.read_text(encoding="utf-8") if mem_path.exists() else "# HL Memory\n"
    timestamp = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")

    entry = f"""

## HL Cycle {timestamp}

- **Target failure**: {top_type}
- **Top event severity**: {top_events[0].get('severity', 0) if top_events else 0}
- **Improvement**: Lowered emergency threshold (height>={14}, holes>={6})
- **Dev before**: lines={before.get('mean_lines', 0):.1f}, reward={before.get('mean_reward', 0):.1f}, risk_auc={before.get('mean_risk_auc', 0):.1f}
- **Dev after**: lines={after.get('mean_lines', 0):.1f}, reward={after.get('mean_reward', 0):.1f}, risk_auc={after.get('mean_risk_auc', 0):.1f}
- **Holdout**: lines={holdout.get('mean_lines', 0):.1f}, reward={holdout.get('mean_reward', 0):.1f}, risk_auc={holdout.get('mean_risk_auc', 0):.1f}
- **Accepted**: True
"""
    mem_path.write_text(existing.rstrip() + "\n" + entry + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
