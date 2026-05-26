import torch
import torch.nn as nn
import torch.nn.functional as F


class DQN(nn.Module):
    architecture_version = "action_conditioned_v1"

    def __init__(self, obs_dim: int, action_dim: int = 40):
        super().__init__()
        self.obs_dim = obs_dim
        self.action_dim = action_dim
        self.board_cells = 20 * 10
        self.board_height = 20
        self.board_width = 10

        self.conv = nn.Sequential(
            nn.Conv2d(1, 32, kernel_size=3, padding=1),
            nn.GroupNorm(4, 32),
            nn.ReLU(),
            nn.Conv2d(32, 64, kernel_size=3, stride=(2, 1), padding=1),
            nn.GroupNorm(8, 64),
            nn.ReLU(),
            nn.Conv2d(64, 64, kernel_size=3, padding=1),
            nn.GroupNorm(8, 64),
            nn.ReLU(),
            nn.AdaptiveAvgPool2d((4, 5)),
        )

        piece_features = obs_dim - self.board_cells
        board_profile_features = self.board_width + 3
        state_features = 64 * 4 * 5 + piece_features + board_profile_features
        self.state_encoder = nn.Sequential(
            nn.Linear(state_features, 256),
            nn.ReLU(),
            nn.Linear(256, 128),
            nn.ReLU(),
        )

        self.value_head = nn.Sequential(
            nn.Linear(128, 128),
            nn.ReLU(),
            nn.Linear(128, 1),
        )

        action_feature_dim = 4 + 2 + 5 + 1 + 4
        self.advantage_head = nn.Sequential(
            nn.Linear(128 + action_feature_dim, 128),
            nn.ReLU(),
            nn.Linear(128, 128),
            nn.ReLU(),
            nn.Linear(128, 1),
        )

        action_ids = torch.arange(action_dim)
        rotations = action_ids // self.board_width
        xs = action_ids % self.board_width
        self.register_buffer("action_rotations", rotations.long(), persistent=False)
        self.register_buffer("action_xs", xs.long(), persistent=False)

    def _board_profile(self, board_flat: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        board = board_flat.reshape(-1, self.board_height, self.board_width)
        y_heights = torch.arange(
            self.board_height,
            0,
            -1,
            dtype=board.dtype,
            device=board.device,
        ).view(1, self.board_height, 1)
        heights = (board > 0.5).to(board.dtype).mul(y_heights).amax(dim=1)
        heights_norm = heights / float(self.board_height)
        aggregate = heights_norm.mean(dim=1, keepdim=True)
        max_height = heights_norm.max(dim=1, keepdim=True)[0]
        roughness = torch.abs(heights_norm[:, 1:] - heights_norm[:, :-1]).mean(dim=1, keepdim=True)
        return torch.cat([heights_norm, aggregate, max_height, roughness], dim=1), heights_norm

    def _action_features(self, heights_norm: torch.Tensor) -> torch.Tensor:
        batch_size = heights_norm.size(0)
        rotations = self.action_rotations.to(heights_norm.device)
        xs = self.action_xs.to(heights_norm.device)

        rot_one_hot = F.one_hot(rotations, num_classes=4).to(heights_norm.dtype)
        x_norm = xs.to(heights_norm.dtype).unsqueeze(1) / float(self.board_width - 1)
        center_distance = torch.abs(x_norm - 0.5) * 2.0
        static_action = torch.cat([rot_one_hot, x_norm, center_distance], dim=1)
        static_action = static_action.unsqueeze(0).expand(batch_size, -1, -1)

        padded_heights = F.pad(heights_norm, (2, 2), mode="replicate")
        local_indices = xs.view(1, self.action_dim, 1) + torch.arange(
            5,
            device=heights_norm.device,
        ).view(1, 1, 5)
        local_indices = local_indices.expand(batch_size, -1, -1)
        local_heights = torch.gather(
            padded_heights.unsqueeze(1).expand(-1, self.action_dim, -1),
            dim=2,
            index=local_indices,
        )
        local_center = local_heights[:, :, 2:3]
        local_deltas = local_heights[:, :, 1:] - local_heights[:, :, :-1]
        local_context = torch.cat([local_heights, local_center, local_deltas], dim=2)
        return torch.cat([static_action, local_context], dim=2)

    def forward(self, obs: torch.Tensor) -> torch.Tensor:
        board_flat = obs[:, :self.board_cells]
        board = board_flat.reshape(-1, 1, self.board_height, self.board_width)
        piece = obs[:, self.board_cells:]
        board_profile, heights_norm = self._board_profile(board_flat)
        b = self.conv(board)
        b = b.reshape(b.size(0), -1)
        state = self.state_encoder(torch.cat([b, piece, board_profile], dim=1))

        action_features = self._action_features(heights_norm)
        repeated_state = state.unsqueeze(1).expand(-1, self.action_dim, -1)
        advantages = self.advantage_head(torch.cat([repeated_state, action_features], dim=2)).squeeze(-1)
        values = self.value_head(state)
        q_values = values + advantages - advantages.mean(dim=1, keepdim=True)
        return torch.nan_to_num(q_values, nan=0.0, posinf=1e6, neginf=-1e6)

    def get_q_values(self, obs: torch.Tensor) -> torch.Tensor:
        return self.forward(obs)

    def select_action(self, obs: torch.Tensor, legal_mask: torch.Tensor, epsilon: float = 0.0) -> int:
        legal_actions = torch.where(legal_mask)[0]
        if len(legal_actions) == 0:
            raise ValueError("no legal actions available")

        if torch.rand(1).item() < epsilon:
            return legal_actions[torch.randint(len(legal_actions), (1,))].item()

        with torch.no_grad():
            q_values = self.forward(obs)
            q_values = q_values.squeeze(0)
            q_values[~legal_mask] = float('-inf')
            action = q_values.argmax(dim=-1).item()
        return action
