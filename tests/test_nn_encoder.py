import pytest
import torch
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from nn.encoder import ObservationEncoder
from tetris_env.env import TetrisEnv


class TestObservationEncoder:
    def test_encoded_shape(self):
        encoder = ObservationEncoder()
        shape = encoder.get_encoded_shape()
        assert isinstance(shape, int)
        assert shape > 0
    
    def test_encode_observation_shape(self):
        encoder = ObservationEncoder()
        env = TetrisEnv()
        obs = env.reset(seed=0)
        
        encoded = encoder.encode_observation(obs)
        assert isinstance(encoded, torch.Tensor)
        assert encoded.shape == (1, encoder.get_encoded_shape())
        assert encoded.dtype == torch.float32
    
    def test_legal_action_mask_shape(self):
        encoder = ObservationEncoder()
        env = TetrisEnv()
        obs = env.reset(seed=0)
        
        mask = encoder.get_legal_action_mask(obs['legal_actions'])
        assert isinstance(mask, torch.Tensor)
        assert mask.shape == (40,)
        assert mask.dtype == torch.bool
        assert mask.sum() > 0
    
    def test_legal_action_mask_correctness(self):
        encoder = ObservationEncoder()
        env = TetrisEnv()
        obs = env.reset(seed=0)
        
        mask = encoder.get_legal_action_mask(obs['legal_actions'])
        legal_count = len(obs['legal_actions'])
        assert mask.sum() == legal_count
        
        for action in obs['legal_actions']:
            assert mask[action] == True
    
    def test_decode_action(self):
        encoder = ObservationEncoder()
        
        rotation, x = encoder.decode_action(0)
        assert rotation == 0
        assert x == 0
        
        rotation, x = encoder.decode_action(15)
        assert rotation == 1
        assert x == 5
        
        rotation, x = encoder.decode_action(35)
        assert rotation == 3
        assert x == 5
    
    def test_multiple_episodes_consistency(self):
        encoder = ObservationEncoder()
        env = TetrisEnv()
        
        for seed in range(5):
            obs = env.reset(seed=seed)
            encoded = encoder.encode_observation(obs)
            assert encoded.shape == (1, encoder.get_encoded_shape())