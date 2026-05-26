from pathlib import Path

from tetris_env.action_space import decode_action, encode_action, inspect_action
from tetris_env.env import TetrisEnv
from tetris_env.replay import load_replay, make_replay, run_replay, save_replay


def test_action_encoding_round_trip():
    action = encode_action(2, 7)
    assert action == 27
    assert decode_action(action) == (2, 7)


def test_legal_actions_are_inspected_as_legal():
    env = TetrisEnv()
    obs = env.reset(seed=0)
    assert obs["legal_actions"]
    for action in obs["legal_actions"]:
        inspected = inspect_action(env.board, env.current_piece, action)
        assert inspected.is_legal, inspected


def test_illegal_action_terminates_with_reason():
    env = TetrisEnv()
    env.reset(seed=0)
    _, reward, done, info = env.step(99)
    assert done
    assert reward == -100.0
    assert info["invalid_action"]
    assert info["invalid_reason"] == "rotation_out_of_range"


def test_replay_is_reproducible(tmp_path: Path):
    env = TetrisEnv()
    obs = env.reset(seed=123)
    actions = []
    rewards = 0.0

    for _ in range(8):
        action = obs["legal_actions"][0]
        actions.append(action)
        obs, reward, done, _ = env.step(action)
        rewards += reward
        if done:
            break

    replay = make_replay(123, "test", actions)
    path = tmp_path / "replay.json"
    save_replay(path, replay)
    loaded = load_replay(path)
    result = run_replay(loaded)

    assert result["steps"] == env.steps
    assert result["lines"] == env.lines_cleared
    assert result["reward"] == rewards
    assert result["final_board"] == env.board
