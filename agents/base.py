"""Shared agent interface helpers."""

from __future__ import annotations

from typing import Any, Dict, Protocol, Sequence, Tuple, runtime_checkable


DecisionInfo = Dict[str, Any]
ActionResult = int | Tuple[int, DecisionInfo]


@runtime_checkable
class Agent(Protocol):
    name: str

    def act(self, obs: Dict[str, Any], legal_actions: Sequence[int]) -> ActionResult:
        """Return an action id, or ``(action_id, decision_info)``."""


def normalize_action_result(result: ActionResult) -> tuple[int, DecisionInfo | None]:
    if isinstance(result, tuple):
        action, decision_info = result
        return action, decision_info
    return result, None
