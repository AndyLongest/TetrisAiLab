# Failure Taxonomy

## Hard failures (terminal)

| Failure type | Description | Example signal | Status |
| --- | --- | --- | --- |
| Top-out | No legal actions remain — episode ends. | `done_reason = "no_legal_actions"` | Tracked |
| Illegal action bug | Agent emits action outside `legal_actions`. | `info.invalid_action = true` | Tracked |
| Replay mismatch | Same seed and actions do not reproduce final state. | Replay test fails. | Tracked |

## Soft failures (quality degradations)

Soft failures are board-quality regressions that do **not** immediately end the
episode but signal structural problems that increase future top-out risk. The
HL maintainer uses these signals for improvement even when the agent survives
all pieces.

| Failure type | Description | Example signal | Detector |
| --- | --- | --- | --- |
| new_hole_created | Placement creates one or more buried empty cells. | `holes(after) > holes(before)` | `failure_miner.py` |
| new_covered_hole_created | Covered-hole count increases (holes under >= 2 filled cells). | `covered_holes(after) > covered_holes(before)+1` | `failure_miner.py` |
| max_height_jump | Column height increases sharply (>= 3). | `max_height(after) - max_height(before) >= 3` | `failure_miner.py` |
| bumpiness_jump | Surface roughness increases sharply (>= 6). | `bumpiness(after) - bumpiness(before) >= 6` | `failure_miner.py` |
| blocked_i_well | A deep well (>= 4) forms with tall neighbours — hard to fill. | `max(well_depths) >= 4` | `failure_miner.py` |
| high_risk_state | Board enters a high-risk state (risk_score > 180). | `risk_score(after) > 180` | `failure_miner.py` |
| risk_score_spike | Risk score spikes sharply (>= 2.5x). | `risk_score(after) / risk_score(before) >= 2.5` | `failure_miner.py` |
| line_clear_with_bad_structure | Lines cleared but structural problems remain. | `lines_cleared > 0` and `holes >= 4` and `covered_holes >= 2` | `failure_miner.py` |
| emergency_mode_late_or_missing | Emergency mode not triggered when board is bad. | `mode=normal` but `height >= 14` or `holes >= 6` | `failure_miner.py` |

## Risk metrics

The `risk_score(board)` function combines:

| Term | Weight | Rationale |
| --- | --- | --- |
| `covered_holes` | 8.0 | Hardest to fix — needs multiple line clears |
| `holes` | 5.0 | Standard structural flaw |
| `max_height` | 2.0 | Correlated with top-out risk |
| `aggregate_height` | 0.8 | Overall stack height |
| `bumpiness` | 1.2 | Rough surface limits placement options |
| `blocked_well_score` | 4.0 | Deep wells beside tall stacks |
| `danger_zone` | 10.0 | Cells in top 7 rows — immediate threat |

## HL maintainer feedback loop

Failure is **not** only top-out. The maintainer:

1. Prioritises top-out episodes (terminal failure)
2. Then `risk_auc` highest episodes (sustained risk)
3. Then `covered_hole_creation_count` highest episodes (structural damage)
4. Then `max_risk` highest episodes (acute risk spikes)
5. Then holdout regression episodes (generalisation gap)

Each HL cycle records its findings and changes in `docs/HL_MEMORY.md`.
