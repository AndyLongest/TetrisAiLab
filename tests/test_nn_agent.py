import pytest
import torch
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from nn.encoder import ObservationEncoder
from nn.dqn import DQN
from agents.nn_agent import NNAgent
from tetris_env.env import TetrisEnv


class TestNNAgent:
    def test_nn_agent_never_returns_illegal_action(self):
        env = TetrisEnv()
        obs = env.reset(seed=0)
        
        with tempfile.TemporaryDirectory() as tmpdir:
            checkpoint_path = Path(tmpdir) / "test_checkpoint.pt"
            
            encoder = ObservationEncoder()
            model = DQN(obs_dim=encoder.get_encoded_shape(), action_dim=40)
            torch.save({
                'architecture_version': model.architecture_version,
                'model_state_dict': model.state_dict(),
                'target_model_state_dict': model.state_dict(),
                'optimizer_state_dict': {},
                'training_step': 0,
                'best_eval_reward': 0.0
            }, checkpoint_path)
            
            agent = NNAgent(checkpoint_path)
            
            for _ in range(50):
                action, decision_info = agent.act(obs, obs['legal_actions'])
                assert action in obs['legal_actions'], f"Action {action} not in legal actions {obs['legal_actions']}"
                assert 'method' in decision_info
                assert decision_info['method'] == 'nn_dqn'
                assert 'checkpoint' in decision_info
                assert 'selected_action' in decision_info
                assert decision_info['selected_action'] == action
                assert 'top_candidates' in decision_info
                assert len(decision_info['top_candidates']) > 0
                
                obs, reward, done, info = env.step(action)
                if done:
                    break
    
    def test_nn_agent_decision_info_structure(self):
        env = TetrisEnv()
        obs = env.reset(seed=0)
        
        with tempfile.TemporaryDirectory() as tmpdir:
            checkpoint_path = Path(tmpdir) / "test_checkpoint.pt"
            
            encoder = ObservationEncoder()
            model = DQN(obs_dim=encoder.get_encoded_shape(), action_dim=40)
            torch.save({
                'architecture_version': model.architecture_version,
                'model_state_dict': model.state_dict(),
                'target_model_state_dict': model.state_dict(),
                'optimizer_state_dict': {},
                'training_step': 0,
                'best_eval_reward': 0.0
            }, checkpoint_path)
            
            agent = NNAgent(checkpoint_path)
            action, decision_info = agent.act(obs, obs['legal_actions'])
            
            assert 'method' in decision_info
            assert 'checkpoint' in decision_info
            assert 'selected_action' in decision_info
            assert 'top_candidates' in decision_info
            
            top_candidate = decision_info['top_candidates'][0]
            assert 'action' in top_candidate
            assert 'q_value' in top_candidate
            assert 'rotation' in top_candidate
            assert 'x' in top_candidate
    
    def test_nn_agent_with_explicit_legal_actions(self):
        env = TetrisEnv()
        obs = env.reset(seed=0)
        
        with tempfile.TemporaryDirectory() as tmpdir:
            checkpoint_path = Path(tmpdir) / "test_checkpoint.pt"
            
            encoder = ObservationEncoder()
            model = DQN(obs_dim=encoder.get_encoded_shape(), action_dim=40)
            torch.save({
                'architecture_version': model.architecture_version,
                'model_state_dict': model.state_dict(),
                'target_model_state_dict': model.state_dict(),
                'optimizer_state_dict': {},
                'training_step': 0,
                'best_eval_reward': 0.0
            }, checkpoint_path)
            
            agent = NNAgent(checkpoint_path)
            
            legal_subset = obs['legal_actions'][:3]
            action, decision_info = agent.act(obs, legal_subset)
            
            assert action in legal_subset
            assert action in obs['legal_actions']
