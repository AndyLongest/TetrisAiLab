import math
import json
from pathlib import Path
from typing import Dict, Any, Optional

import torch
import torch.nn.functional as F

from .encoder import ObservationEncoder
from .dqn import DQN
from .replay_buffer import ReplayBuffer
from tetris_env.env import TetrisEnv


def _cosine_warmup_lambda(step: int, warmup_steps: int, total_steps: int, min_multiplier: float) -> float:
    if warmup_steps > 0 and step < warmup_steps:
        return step / warmup_steps
    progress = (step - warmup_steps) / max(1, total_steps - warmup_steps)
    multiplier = 0.5 * (1.0 + math.cos(math.pi * progress))
    return max(min_multiplier, multiplier)


class DQNTrainer:
    def __init__(
        self,
        encoder: ObservationEncoder,
        model: DQN,
        buffer: ReplayBuffer,
        device: str = "cpu",
        lr: float = 1e-4,
        gamma: float = 0.99,
        batch_size: int = 64,
        target_update_freq: int = 1000
    ):
        self.encoder = encoder
        self.model = model.to(device)
        self.target_model = DQN(model.obs_dim, model.action_dim).to(device)
        self.target_model.load_state_dict(self.model.state_dict())
        self.buffer = buffer
        self.device = device
        self.gamma = gamma
        self.batch_size = batch_size
        self.target_update_freq = target_update_freq

        self.base_lr = lr
        self.optimizer = torch.optim.Adam(self.model.parameters(), lr=lr)
        self.scheduler: torch.optim.lr_scheduler.LambdaLR | None = None
        self.training_step = 0
        self.best_eval_reward = float('-inf')
        self.metrics = []
    
    def train_step(self) -> Dict[str, float]:
        if len(self.buffer) < self.batch_size:
            return {}
        
        batch = self.buffer.sample(self.batch_size)
        
        obs = batch['obs'].squeeze(1).to(self.device)
        actions = batch['actions'].to(self.device)
        rewards = batch['rewards'].to(self.device)
        next_obs = batch['next_obs'].squeeze(1).to(self.device)
        dones = batch['dones'].to(self.device)
        next_legal_masks = batch['next_legal_masks'].to(self.device)
        
        q_values = self.model(obs)
        selected_q_values = q_values[torch.arange(len(actions)), actions]
        
        with torch.no_grad():
            next_online_q = self.model(next_obs)
            next_online_q = next_online_q.masked_fill(~next_legal_masks, float("-inf"))
            next_actions = next_online_q.argmax(dim=-1)

            next_target_q = self.target_model(next_obs)
            next_target_q = next_target_q.masked_fill(~next_legal_masks, 0.0)
            max_next_q = next_target_q.gather(1, next_actions.unsqueeze(1)).squeeze(1)
            has_next_action = next_legal_masks.any(dim=1).to(rewards.dtype)
            max_next_q = max_next_q * has_next_action
            target_q = rewards + (1 - dones) * self.gamma * max_next_q
        
        loss = F.smooth_l1_loss(selected_q_values.squeeze(), target_q)
        if not torch.isfinite(loss):
            return {
                'loss': float('nan'),
                'q_mean': torch.nan_to_num(q_values).mean().item(),
                'lr': self.optimizer.param_groups[0]['lr'],
                'skipped_nonfinite': 1.0,
            }
        
        self.optimizer.zero_grad()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(self.model.parameters(), max_norm=10.0)
        self.optimizer.step()
        
        if self.scheduler is not None:
            self.scheduler.step()

        if self.training_step % self.target_update_freq == 0:
            self.target_model.load_state_dict(self.model.state_dict())
        
        self.training_step += 1
        metrics = {'loss': loss.item(), 'q_mean': q_values.mean().item(), 'lr': self.optimizer.param_groups[0]['lr']}
        return metrics
    
    def collect_episode(self, env: TetrisEnv, epsilon: float) -> Dict[str, Any]:
        obs = env.reset()
        encoded_obs = self.encoder.encode_observation(obs)
        legal_mask = self.encoder.get_legal_action_mask(obs['legal_actions'])
        
        episode_reward = 0.0
        steps = 0
        
        while not env.done:
            action = self.model.select_action(encoded_obs, legal_mask, epsilon)
            next_obs, reward, done, info = env.step(action)
            
            next_encoded_obs = self.encoder.encode_observation(next_obs)
            next_legal_mask = self.encoder.get_legal_action_mask(next_obs['legal_actions'])
            
            self.buffer.push(
                encoded_obs.cpu(),
                action,
                reward,
                next_encoded_obs.cpu(),
                done,
                legal_mask.cpu(),
                next_legal_mask.cpu()
            )
            
            obs = next_obs
            encoded_obs = next_encoded_obs
            legal_mask = next_legal_mask
            episode_reward += reward
            steps += 1
        
        return {
            'reward': episode_reward,
            'steps': steps,
            'lines': env.lines_cleared
        }
    
    def train(
        self,
        total_steps: int,
        eval_freq: int = 1000,
        eval_episodes: int = 8,
        epsilon_start: float = 1.0,
        epsilon_end: float = 0.1,
        epsilon_decay: float = 0.995,
        save_dir: Optional[Path] = None,
        lr_schedule: str = "cosine",
        warmup_steps: int = 0,
        min_lr: float = 1e-5,
        checkpoint_freq: int = 0,
    ):
        epsilon = epsilon_start
        current_step = 0
        env = TetrisEnv()

        if lr_schedule == "cosine":
            min_multiplier = min_lr / self.base_lr if self.base_lr > 0 else 0.0
            self.scheduler = torch.optim.lr_scheduler.LambdaLR(
                self.optimizer,
                lr_lambda=lambda s: _cosine_warmup_lambda(s, warmup_steps, total_steps, min_multiplier),
            )
        else:
            self.scheduler = None
        
        while current_step < total_steps:
            obs = env.reset()
            encoded_obs = self.encoder.encode_observation(obs)
            legal_mask = self.encoder.get_legal_action_mask(obs['legal_actions'])
            
            while not env.done and current_step < total_steps:
                action = self.model.select_action(encoded_obs, legal_mask, epsilon)
                next_obs, reward, done, info = env.step(action)
                
                next_encoded_obs = self.encoder.encode_observation(next_obs)
                next_legal_mask = self.encoder.get_legal_action_mask(next_obs['legal_actions'])
                
                self.buffer.push(
                    encoded_obs.cpu(),
                    action,
                    reward,
                    next_encoded_obs.cpu(),
                    done,
                    legal_mask.cpu(),
                    next_legal_mask.cpu()
                )
                
                obs = next_obs
                encoded_obs = next_encoded_obs
                legal_mask = next_legal_mask
                current_step += 1
                
                train_metrics = self.train_step()
                if train_metrics:
                    self.metrics.append({
                        'step': current_step,
                        'epsilon': epsilon,
                        **train_metrics
                    })
                
                if current_step % eval_freq == 0:
                    eval_stats = self.evaluate(eval_episodes)
                    self.metrics[-1]['eval_mean_reward'] = eval_stats['mean_reward']
                    self.metrics[-1]['eval_mean_lines'] = eval_stats['mean_lines']
                    
                    if eval_stats['mean_reward'] > self.best_eval_reward:
                        self.best_eval_reward = eval_stats['mean_reward']
                        if save_dir:
                            self.save_checkpoint(save_dir / 'checkpoints' / 'best.pt')
                    
                    if save_dir:
                        self.save_checkpoint(save_dir / 'checkpoints' / 'latest.pt')
                        self.save_metrics(save_dir / 'train_metrics.jsonl')
                        if checkpoint_freq > 0 and current_step % checkpoint_freq == 0:
                            self.save_checkpoint(save_dir / 'checkpoints' / f'step_{current_step:06d}.pt')
                    
                    print(f"Step {current_step}, epsilon: {epsilon:.3f}, "
                          f"eval reward: {eval_stats['mean_reward']:.2f}, "
                          f"eval lines: {eval_stats['mean_lines']:.1f}")
                
                epsilon = max(epsilon_end, epsilon * epsilon_decay)
        
        if save_dir:
            self.save_checkpoint(save_dir / 'checkpoints' / 'latest.pt')
            if checkpoint_freq > 0:
                self.save_checkpoint(save_dir / 'checkpoints' / f'step_{current_step:06d}.pt')
            self.save_metrics(save_dir / 'train_metrics.jsonl')

        return self.metrics
    
    def evaluate(self, num_episodes: int) -> Dict[str, float]:
        env = TetrisEnv()
        total_reward = 0.0
        total_lines = 0
        
        for _ in range(num_episodes):
            obs = env.reset()
            encoded_obs = self.encoder.encode_observation(obs)
            legal_mask = self.encoder.get_legal_action_mask(obs['legal_actions'])
            
            episode_reward = 0.0
            
            while not env.done:
                action = self.model.select_action(encoded_obs, legal_mask, epsilon=0.0)
                obs, reward, done, info = env.step(action)
                encoded_obs = self.encoder.encode_observation(obs)
                legal_mask = self.encoder.get_legal_action_mask(obs['legal_actions'])
                episode_reward += reward
            
            total_reward += episode_reward
            total_lines += env.lines_cleared
        
        return {
            'mean_reward': total_reward / num_episodes,
            'mean_lines': total_lines / num_episodes
        }
    
    def save_checkpoint(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        torch.save({
            'architecture_version': getattr(self.model, 'architecture_version', 'unknown'),
            'model_state_dict': self.model.state_dict(),
            'target_model_state_dict': self.target_model.state_dict(),
            'optimizer_state_dict': self.optimizer.state_dict(),
            'training_step': self.training_step,
            'best_eval_reward': self.best_eval_reward
        }, path)
    
    def load_checkpoint(self, path: Path):
        checkpoint = torch.load(path, map_location=self.device)
        expected_arch = getattr(self.model, 'architecture_version', 'unknown')
        checkpoint_arch = checkpoint.get('architecture_version', 'legacy')
        if checkpoint_arch != expected_arch:
            raise ValueError(
                f"checkpoint architecture {checkpoint_arch!r} is incompatible with "
                f"model architecture {expected_arch!r}; retrain the NN checkpoint"
            )
        self.model.load_state_dict(checkpoint['model_state_dict'])
        self.target_model.load_state_dict(checkpoint['target_model_state_dict'])
        self.optimizer.load_state_dict(checkpoint['optimizer_state_dict'])
        self.training_step = checkpoint['training_step']
        self.best_eval_reward = checkpoint['best_eval_reward']
    
    def save_metrics(self, path: Path):
        with open(path, 'w') as f:
            for metric in self.metrics:
                f.write(json.dumps(metric) + '\n')
