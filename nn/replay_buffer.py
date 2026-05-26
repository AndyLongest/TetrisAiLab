import torch
import numpy as np
from typing import Dict, Any, List
from collections import deque
import random


class ReplayBuffer:
    def __init__(self, capacity: int = 10000):
        self.capacity = capacity
        self.buffer = deque(maxlen=capacity)
    
    def push(
        self,
        obs: torch.Tensor,
        action: int,
        reward: float,
        next_obs: torch.Tensor,
        done: bool,
        legal_mask: torch.Tensor,
        next_legal_mask: torch.Tensor
    ):
        self.buffer.append({
            'obs': obs,
            'action': action,
            'reward': reward,
            'next_obs': next_obs,
            'done': done,
            'legal_mask': legal_mask,
            'next_legal_mask': next_legal_mask
        })
    
    def sample(self, batch_size: int) -> Dict[str, Any]:
        batch = random.sample(self.buffer, batch_size)
        
        obs = torch.stack([item['obs'] for item in batch])
        actions = torch.tensor([item['action'] for item in batch], dtype=torch.long)
        rewards = torch.tensor([item['reward'] for item in batch], dtype=torch.float32)
        next_obs = torch.stack([item['next_obs'] for item in batch])
        dones = torch.tensor([item['done'] for item in batch], dtype=torch.float32)
        legal_masks = torch.stack([item['legal_mask'] for item in batch])
        next_legal_masks = torch.stack([item['next_legal_mask'] for item in batch])
        
        return {
            'obs': obs,
            'actions': actions,
            'rewards': rewards,
            'next_obs': next_obs,
            'dones': dones,
            'legal_masks': legal_masks,
            'next_legal_masks': next_legal_masks
        }
    
    def __len__(self) -> int:
        return len(self.buffer)