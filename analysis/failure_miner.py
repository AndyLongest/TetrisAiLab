"""Soft-failure miner that inspects visual replays for board-quality regressions.

Reads replay JSON v2 files, iterates step-by-step comparing board_before
and board_after, and emits failure events to artifacts/failures/failure_events.jsonl.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Sequence

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tetris_env.core import BOARD_HEIGHT, BOARD_WIDTH, Board
from tetris_env.replay import load_replay
from analysis.risk_metrics import (
    aggregate_height,
    blocked_well_score,
    bumpiness,
    covered_holes,
    danger_zone,
    holes,
    max_height,
    metrics_dict,
    risk_score,
    well_depths,
)


# ---------------------------------------------------------------------------
#  Thresholds
# ---------------------------------------------------------------------------

MAX_HEIGHT_JUMP_THRESHOLD = 3
BUMPINESS_JUMP_THRESHOLD = 6
RISK_SPIKE_FACTOR = 2.5          # after / before ratio
HIGH_RISK_THRESHOLD = 180.0
EMERGENCY_HEIGHT = 15
EMERGENCY_HOLES = 8
BLOCKED_WELL_DEPTH = 4
COVERED_HOLE_NEW_MINIMUM = 1


# ---------------------------------------------------------------------------
#  Failure detection functions
# ---------------------------------------------------------------------------

def _before_after(step: Dict[str, Any]) -> tuple[Board, Board]:
    return step["board_before"], step["board_after"]


def detect_new_hole(step: Dict[str, Any]) -> Dict[str, Any] | None:
    """Hole count increased after placement."""
    before, after = _before_after(step)
    h_before, h_after = holes(before), holes(after)
    if h_after > h_before:
        return {
            "failure_type": "new_hole_created",
            "severity": (h_after - h_before) * 2,
            "detail": f"holes {h_before}→{h_after} (+{h_after - h_before})",
        }
    return None


def detect_new_covered_hole(step: Dict[str, Any]) -> Dict[str, Any] | None:
    """Covered-hole count increased."""
    before, after = _before_after(step)
    ch_before, ch_after = covered_holes(before), covered_holes(after)
    if ch_after > ch_before + COVERED_HOLE_NEW_MINIMUM - 1:
        return {
            "failure_type": "new_covered_hole_created",
            "severity": (ch_after - ch_before) * 3,
            "detail": f"covered_holes {ch_before}→{ch_after} (+{ch_after - ch_before})",
        }
    return None


def detect_max_height_jump(step: Dict[str, Any]) -> Dict[str, Any] | None:
    """Max column height jumped significantly."""
    before, after = _before_after(step)
    mh_before, mh_after = max_height(before), max_height(after)
    jump = mh_after - mh_before
    if jump >= MAX_HEIGHT_JUMP_THRESHOLD:
        return {
            "failure_type": "max_height_jump",
            "severity": jump,
            "detail": f"max_height {mh_before}→{mh_after} (+{jump})",
        }
    return None


def detect_bumpiness_jump(step: Dict[str, Any]) -> Dict[str, Any] | None:
    """Bumpiness increased sharply."""
    before, after = _before_after(step)
    b_before, b_after = bumpiness(before), bumpiness(after)
    jump = b_after - b_before
    if jump >= BUMPINESS_JUMP_THRESHOLD:
        return {
            "failure_type": "bumpiness_jump",
            "severity": jump * 0.5,
            "detail": f"bumpiness {b_before}→{b_after} (+{jump})",
        }
    return None


def detect_blocked_i_well(step: Dict[str, Any]) -> Dict[str, Any] | None:
    """Deep well (>=4 cells) appeared or persisted that blocks I-piece usage."""
    before, after = _before_after(step)
    w_before = max(well_depths(before)) if well_depths(before) else 0
    w_after = max(well_depths(after)) if well_depths(after) else 0
    if w_after >= BLOCKED_WELL_DEPTH and w_before < BLOCKED_WELL_DEPTH:
        return {
            "failure_type": "blocked_i_well",
            "severity": w_after,
            "detail": f"well depths max {w_before}→{w_after}",
        }
    return None


def detect_high_risk_state(step: Dict[str, Any]) -> Dict[str, Any] | None:
    """Board entered a high-risk state (risk_score > threshold)."""
    _, after = _before_after(step)
    rs = risk_score(after)
    if rs > HIGH_RISK_THRESHOLD:
        return {
            "failure_type": "high_risk_state",
            "severity": rs - HIGH_RISK_THRESHOLD,
            "detail": f"risk_score={rs:.1f}",
        }
    return None


def detect_risk_score_spike(step: Dict[str, Any]) -> Dict[str, Any] | None:
    """Risk score spiked sharply relative to before."""
    before, after = _before_after(step)
    rs_before, rs_after = risk_score(before), risk_score(after)
    if rs_before > 0 and rs_after / rs_before >= RISK_SPIKE_FACTOR:
        return {
            "failure_type": "risk_score_spike",
            "severity": rs_after - rs_before,
            "detail": f"risk_score {rs_before:.1f}→{rs_after:.1f} (×{rs_after / rs_before:.2f})",
        }
    return None


def detect_line_clear_with_bad_structure(step: Dict[str, Any]) -> Dict[str, Any] | None:
    """Line was cleared but the resulting board still has serious problems."""
    if step.get("lines_cleared", 0) <= 0:
        return None
    _, after = _before_after(step)
    h = holes(after)
    ch = covered_holes(after)
    mh = max_height(after)
    if h >= 4 and ch >= 2:
        return {
            "failure_type": "line_clear_with_bad_structure",
            "severity": h + ch * 2,
            "detail": f"cleared {step['lines_cleared']} lines, holes={h} covered_holes={ch} max_h={mh}",
        }
    return None


def detect_emergency_mode_late_or_missing(step: Dict[str, Any]) -> Dict[str, Any] | None:
    """Check if emergency mode should have been triggered but wasn't.

    We infer via decision_info; if mode is 'normal' but board state suggests
    emergency, it is a missed emergency detection.
    """
    _, after = _before_after(step)
    decision = step.get("decision_info", {})
    mode = decision.get("mode", "unknown")
    h = holes(after)
    mh = max_height(after)
    if mode == "normal" and (mh >= EMERGENCY_HEIGHT or h >= EMERGENCY_HOLES):
        return {
            "failure_type": "emergency_mode_late_or_missing",
            "severity": max(mh - EMERGENCY_HEIGHT, h - EMERGENCY_HOLES),
            "detail": f"mode={mode} max_h={mh} holes={h} — emergency thresholds h>={EMERGENCY_HEIGHT} or holes>={EMERGENCY_HOLES}",
        }
    return None


# ---------------------------------------------------------------------------
#  Pipeline
# ---------------------------------------------------------------------------

FAILURE_DETECTORS = [
    detect_new_hole,
    detect_new_covered_hole,
    detect_max_height_jump,
    detect_bumpiness_jump,
    detect_blocked_i_well,
    detect_high_risk_state,
    detect_risk_score_spike,
    detect_line_clear_with_bad_structure,
    detect_emergency_mode_late_or_missing,
]


def mine_replay(replay: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Scan a single visual replay and return a list of failure events."""
    events: List[Dict[str, Any]] = []
    agent_info = replay.get("agent", {})
    agent_name = agent_info.get("name", "unknown")
    seed = replay.get("seed", 0)

    for idx, step in enumerate(replay.get("steps", [])):
        episode = idx  # one episode per replay file
        piece = step.get("current_piece", "?")
        next_p = step.get("next_piece", "?")
        action = step.get("action", {}).get("id", -1)
        before_metrics = metrics_dict(step.get("board_before", []))
        after_metrics = metrics_dict(step.get("board_after", []))

        for detector in FAILURE_DETECTORS:
            result = detector(step)
            if result is None:
                continue
            entry = {
                "agent": agent_name,
                "seed": seed,
                "episode": episode,
                "step": step.get("step", idx),
                "failure_type": result["failure_type"],
                "severity": round(result["severity"], 2),
                "action": action,
                "current_piece": piece,
                "next_piece": next_p,
                "explanation": result["detail"],
                "before_metrics": {k: round(v, 2) for k, v in before_metrics.items()},
                "after_metrics": {k: round(v, 2) for k, v in after_metrics.items()},
            }
            events.append(entry)
    return events


def mine_replays(replay_paths: Sequence[Path]) -> List[Dict[str, Any]]:
    """Scan multiple replay files and return a flat list of failure events."""
    all_events: List[Dict[str, Any]] = []
    for rp in replay_paths:
        try:
            replay = load_replay(rp)
        except Exception as exc:
            print(f"[failure_miner] skip {rp}: {exc}", file=sys.stderr)
            continue
        all_events.extend(mine_replay(replay))
    return all_events


# ---------------------------------------------------------------------------
#  CLI
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Mine soft failures from replay JSON files.")
    parser.add_argument("--replay-dir", required=True, help="Directory of replay JSON files.")
    parser.add_argument("--out", default=None, help="Output path for failure_events.jsonl")
    parser.add_argument("--max-files", type=int, default=0, help="Limit replay files (0 = all)")
    args = parser.parse_args()

    replay_dir = Path(args.replay_dir)
    if not replay_dir.is_dir():
        print(f"replay-dir not found: {replay_dir}", file=sys.stderr)
        sys.exit(1)

    paths = sorted(replay_dir.glob("*.json"))
    if args.max_files > 0:
        paths = paths[: args.max_files]

    events = mine_replays(paths)

    out_path = Path(args.out) if args.out else ROOT / "artifacts" / "failures" / "failure_events.jsonl"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with out_path.open("w", encoding="utf-8") as fh:
        for event in events:
            fh.write(json.dumps(event, sort_keys=True) + "\n")

    # Summary
    by_type: Dict[str, int] = {}
    for evt in events:
        ft = evt["failure_type"]
        by_type[ft] = by_type.get(ft, 0) + 1

    print(json.dumps({
        "replay_files_scanned": len(paths),
        "total_failure_events": len(events),
        "by_type": by_type,
        "output": str(out_path),
    }, indent=2))


if __name__ == "__main__":
    main()
