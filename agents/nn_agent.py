from __future__ import annotations

import math
import torch
from pathlib import Path
from typing import Any, Dict, Sequence

from .base import ActionResult
from nn.encoder import ObservationEncoder
from nn.dqn import DQN


def _safe_float(value: float) -> float:
    if math.isnan(value) or math.isinf(value):
        return 0.0
    return float(value)


class NNAgent:
    name = "nn"
    version = "v0"

    def __init__(self, checkpoint_path: str | Path, device: str = "cpu"):
        self.checkpoint_path = Path(checkpoint_path)
        self.device = device
        self.encoder = ObservationEncoder(device=device)
        self.model = DQN(obs_dim=self.encoder.get_encoded_shape(), action_dim=40).to(device)
        self.load_checkpoint()
        self.last_decision_info = None

    def load_checkpoint(self):
        checkpoint = torch.load(self.checkpoint_path, map_location=self.device)
        expected_arch = getattr(self.model, "architecture_version", "unknown")
        checkpoint_arch = checkpoint.get("architecture_version", "legacy")
        if checkpoint_arch != expected_arch:
            raise ValueError(
                f"checkpoint architecture {checkpoint_arch!r} is incompatible with "
                f"model architecture {expected_arch!r}; retrain the NN checkpoint"
            )
        self.model.load_state_dict(checkpoint['model_state_dict'])
        self.model.eval()

    def act(self, obs: Dict[str, Any], legal_actions: Sequence[int] | None = None) -> ActionResult:
        legal = list(legal_actions if legal_actions is not None else obs["legal_actions"])
        if not legal:
            raise ValueError("no legal actions available")

        encoded_obs = self.encoder.encode_observation(obs)
        legal_mask = self.encoder.get_legal_action_mask(legal)

        with torch.no_grad():
            q_values = self.model.get_q_values(encoded_obs)
            
            masked_q_values = q_values.clone()
            masked_q_values[0, ~legal_mask] = float('-inf')
            
            action = masked_q_values.argmax(dim=-1).item()
            
            top_k = 5
            top_candidates = []
            legal_q_values = q_values[0][legal_mask]
            legal_actions_tensor = torch.tensor(legal)
            _, top_indices = legal_q_values.topk(min(top_k, len(legal)))
            
            for idx in top_indices:
                candidate_action = legal_actions_tensor[idx].item()
                candidate_q = _safe_float(legal_q_values[idx].item())
                rotation, x = self.encoder.decode_action(candidate_action)
                top_candidates.append({
                    'action': int(candidate_action),
                    'q_value': round(candidate_q, 4),
                    'rotation': int(rotation),
                    'x': int(x)
                })

        decision_info = {
            "method": "nn_dqn",
            "checkpoint": str(self.checkpoint_path),
            "selected_action": action,
            "top_candidates": top_candidates,
        }
        self.last_decision_info = decision_info
        return action, decision_info
