from agents.heuristic_hl import HeuristicHLAgent
from agents.heuristic_hl_hole_avoidance import HeuristicHLAgent as HeuristicHLHoleAvoidanceAgent
from agents.heuristic_hl_seed import HeuristicHLAgent as HeuristicHLSeedAgent
from agents.heuristic_v0 import HeuristicV0Agent
from agents.random_agent import RandomAgent
from experiments.run_eval import run_episode
from tetris_env.env import TetrisEnv
from tetris_env.features import aggregate_height, bumpiness, column_heights, count_holes, max_height


def _obs(seed=0):
    env = TetrisEnv()
    obs = env.reset(seed=seed)
    return obs


def _action(result):
    return result[0] if isinstance(result, tuple) else result


def test_random_agent_returns_legal_action():
    obs = _obs()
    action = _action(RandomAgent(seed=0).act(obs, obs["legal_actions"]))
    assert action in obs["legal_actions"]


def test_heuristic_v0_returns_legal_action():
    obs = _obs()
    action = _action(HeuristicV0Agent(seed=0).act(obs, obs["legal_actions"]))
    assert action in obs["legal_actions"]


def test_heuristic_hl_returns_legal_action():
    obs = _obs()
    action = _action(HeuristicHLAgent(seed=0).act(obs, obs["legal_actions"]))
    assert action in obs["legal_actions"]


def test_optional_hl_history_agents_return_legal_actions():
    obs = _obs()
    for agent_cls in (HeuristicHLSeedAgent, HeuristicHLHoleAvoidanceAgent):
        action = _action(agent_cls(seed=0).act(obs, obs["legal_actions"]))
        assert action in obs["legal_actions"]


def test_features_height_holes_bumpiness():
    board = [[0 for _ in range(10)] for _ in range(20)]
    board[19][0] = 1
    board[18][0] = 1
    board[19][1] = 1
    board[17][2] = 1
    board[19][2] = 1

    assert column_heights(board)[:3] == [2, 1, 3]
    assert aggregate_height(board) == 6
    assert max_height(board) == 3
    assert count_holes(board) == 1
    assert bumpiness(board) >= 3


def test_run_eval_with_registered_non_nn_agents():
    for agent_name in (
        "random",
        "heuristic_v0",
        "heuristic_hl",
        "heuristic_hl_seed",
        "heuristic_hl_hole_avoidance",
    ):
        result = run_episode(agent_name, episode_seed=0, max_steps=2, run_name="test")
        assert result["agent"] == agent_name
        assert result["steps"] <= 2
        assert result["replay"]["version"] == 2


def test_replay_contains_decision_info_for_heuristic_agents():
    for agent_name in ("heuristic_v0", "heuristic_hl"):
        result = run_episode(agent_name, episode_seed=0, max_steps=1, run_name="test")
        step = result["replay"]["steps"][0]
        assert "decision_info" in step
        assert step["decision_info"]["method"] == agent_name
