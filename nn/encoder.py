import torch
from typing import Dict, Any, Tuple
from tetris_env.core import BOARD_HEIGHT, BOARD_WIDTH, PIECE_TYPES, rotation_count


class ObservationEncoder:
    def __init__(self, device: str = "cpu"):
        self.device = device
        self.num_pieces = len(PIECE_TYPES)
        self.max_rotations = 4
        self.action_space_size = 40
        self.piece_to_idx = {piece: idx for idx, piece in enumerate(PIECE_TYPES)}

    def encode_observation(self, obs: Dict[str, Any]) -> torch.Tensor:
        board = torch.tensor(obs["board"], dtype=torch.float32, device=self.device)
        current_piece = self._encode_piece(obs["current_piece"])
        next_piece = self._encode_piece(obs["next_piece"])
        
        encoded = torch.cat([
            board.flatten(),
            current_piece.flatten(),
            next_piece.flatten()
        ]).unsqueeze(0)
        
        return encoded

    def _encode_piece(self, piece: str) -> torch.Tensor:
        piece_idx = self.piece_to_idx[piece]
        one_hot = torch.zeros(self.num_pieces, dtype=torch.float32, device=self.device)
        one_hot[piece_idx] = 1.0
        
        rotations = rotation_count(piece)
        rotation_one_hot = torch.zeros(self.max_rotations, dtype=torch.float32, device=self.device)
        for r in range(rotations):
            rotation_one_hot[r] = 1.0
        
        return torch.cat([one_hot, rotation_one_hot])

    def get_legal_action_mask(self, legal_actions: list[int]) -> torch.Tensor:
        mask = torch.zeros(self.action_space_size, dtype=torch.bool, device=self.device)
        for action in legal_actions:
            mask[action] = True
        return mask

    def get_encoded_shape(self) -> Tuple[int, int]:
        board_channels = BOARD_HEIGHT * BOARD_WIDTH
        piece_channels = self.num_pieces + self.max_rotations
        total_channels = board_channels + 2 * piece_channels
        return total_channels

    def decode_action(self, action_id: int) -> Tuple[int, int]:
        return divmod(action_id, BOARD_WIDTH)