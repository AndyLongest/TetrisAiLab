import pytest
import json
import torch
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from nn.encoder import ObservationEncoder
from nn.dqn import DQN
from nn.replay_buffer import ReplayBuffer
from nn.trainer import DQNTrainer
from tetris_env.env import TetrisEnv


class TestNNTrainingSmoke:
    def test_trainer_initialization(self):
        encoder = ObservationEncoder()
        model = DQN(obs_dim=encoder.get_encoded_shape(), action_dim=40)
        buffer = ReplayBuffer(capacity=100)
        
        trainer = DQNTrainer(encoder, model, buffer)
        
        assert trainer.model is not None
        assert trainer.target_model is not None
        assert trainer.buffer is not None
        assert trainer.training_step == 0
        assert trainer.best_eval_reward == float('-inf')
    
    def test_replay_buffer_operations(self):
        buffer = ReplayBuffer(capacity=10)
        
        obs = torch.zeros(300)
        next_obs = torch.ones(300)
        legal_mask = torch.zeros(40, dtype=torch.bool)
        legal_mask[0] = True
        next_legal_mask = torch.zeros(40, dtype=torch.bool)
        next_legal_mask[1] = True
        
        buffer.push(obs, 0, 1.0, next_obs, False, legal_mask, next_legal_mask)
        assert len(buffer) == 1
        
        buffer.push(obs, 1, 2.0, next_obs, True, legal_mask, next_legal_mask)
        assert len(buffer) == 2
        
        batch = buffer.sample(2)
        assert 'obs' in batch
        assert 'actions' in batch
        assert 'rewards' in batch
        assert 'next_obs' in batch
        assert 'dones' in batch
        assert 'legal_masks' in batch
        assert 'next_legal_masks' in batch
        assert batch['obs'].shape[0] == 2
    
    def test_trainer_save_load_checkpoint(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            checkpoint_path = Path(tmpdir) / "checkpoint.pt"
            
            encoder = ObservationEncoder()
            model = DQN(obs_dim=encoder.get_encoded_shape(), action_dim=40)
            buffer = ReplayBuffer(capacity=100)
            
            trainer = DQNTrainer(encoder, model, buffer)
            trainer.training_step = 100
            trainer.best_eval_reward = 50.0
            
            trainer.save_checkpoint(checkpoint_path)
            assert checkpoint_path.exists()
            
            new_encoder = ObservationEncoder()
            new_model = DQN(obs_dim=new_encoder.get_encoded_shape(), action_dim=40)
            new_buffer = ReplayBuffer(capacity=100)
            new_trainer = DQNTrainer(new_encoder, new_model, new_buffer)
            
            new_trainer.load_checkpoint(checkpoint_path)
            assert new_trainer.training_step == 100
            assert new_trainer.best_eval_reward == 50.0
    
    def test_minimal_training_loop(self):
        encoder = ObservationEncoder()
        model = DQN(obs_dim=encoder.get_encoded_shape(), action_dim=40)
        buffer = ReplayBuffer(capacity=1000)
        trainer = DQNTrainer(encoder, model, buffer)
        
        env = TetrisEnv()
        obs = env.reset(seed=0)
        
        for _ in range(5):
            encoded_obs = encoder.encode_observation(obs)
            legal_mask = encoder.get_legal_action_mask(obs['legal_actions'])
            
            action = model.select_action(encoded_obs, legal_mask, epsilon=1.0)
            next_obs, reward, done, info = env.step(action)
            
            next_encoded_obs = encoder.encode_observation(next_obs)
            next_legal_mask = encoder.get_legal_action_mask(next_obs['legal_actions'])
            
            buffer.push(
                encoded_obs.cpu(),
                action,
                reward,
                next_encoded_obs.cpu(),
                done,
                legal_mask.cpu(),
                next_legal_mask.cpu()
            )
            
            obs = next_obs
            if done:
                break
        
        assert len(buffer) > 0
        
        metrics = trainer.train_step()
        assert 'loss' in metrics or len(metrics) == 0

    def test_terminal_transition_with_empty_legal_mask_has_finite_loss(self):
        encoder = ObservationEncoder()
        model = DQN(obs_dim=encoder.get_encoded_shape(), action_dim=40)
        buffer = ReplayBuffer(capacity=10)
        trainer = DQNTrainer(encoder, model, buffer, batch_size=2)

        obs = torch.zeros(encoder.get_encoded_shape())
        next_obs = torch.ones(encoder.get_encoded_shape())
        legal_mask = torch.zeros(40, dtype=torch.bool)
        legal_mask[0] = True
        terminal_legal_mask = torch.zeros(40, dtype=torch.bool)

        buffer.push(obs, 0, 1.0, next_obs, True, legal_mask, terminal_legal_mask)
        buffer.push(obs, 0, 1.0, next_obs, True, legal_mask, terminal_legal_mask)

        metrics = trainer.train_step()
        assert metrics["loss"] == pytest.approx(metrics["loss"])
        assert "skipped_nonfinite" not in metrics
    
    def test_full_training_saves_artifacts(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            save_dir = Path(tmpdir)
            
            encoder = ObservationEncoder()
            model = DQN(obs_dim=encoder.get_encoded_shape(), action_dim=40)
            buffer = ReplayBuffer(capacity=1000)
            trainer = DQNTrainer(encoder, model, buffer)
            
            metrics = trainer.train(
                total_steps=500,
                eval_freq=250,
                eval_episodes=2,
                save_dir=save_dir
            )
            
            assert len(metrics) > 0
            assert (save_dir / 'checkpoints' / 'latest.pt').exists()
            assert (save_dir / 'train_metrics.jsonl').exists()
            
            with open(save_dir / 'train_metrics.jsonl', 'r') as f:
                lines = f.readlines()
                assert len(lines) > 0
                
                first_metric = json.loads(lines[0])
                assert 'step' in first_metric
                assert 'epsilon' in first_metric
