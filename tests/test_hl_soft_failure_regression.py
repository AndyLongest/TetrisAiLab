"""Regression tests for HL soft-failure handling.

Ensures:
  - heuristic_hl uses the current accepted HL policy
  - heuristic_hl_seed preserves the original seeded random policy
  - risk_score is higher on messy boards than clean boards
  - holes and covered_holes are detected correctly
  - heuristic_hl replay determinism is preserved
"""

from agents.heuristic_hl import HeuristicHLAgent
from agents.heuristic_hl_seed import HeuristicHLAgent as HeuristicHLSeedAgent
from analysis.risk_metrics import covered_holes, holes, risk_score
from tetris_env.env import TetrisEnv


def test_heuristic_hl_cycle_007_contract():
    agent = HeuristicHLAgent(seed=0)
    env = TetrisEnv()
    obs = env.reset(seed=0)

    action, decision_info = agent.act(obs, obs["legal_actions"])
    assert action in obs["legal_actions"]
    assert decision_info["method"] == "heuristic_hl"
    assert decision_info["mode"] == "two_step_combo_lookahead"
    assert "cost" in decision_info["score_breakdown"]


def test_heuristic_hl_seed_policy_is_random_contract():
    agent = HeuristicHLSeedAgent(seed=0)
    env = TetrisEnv()
    obs = env.reset(seed=0)

    action, decision_info = agent.act(obs, obs["legal_actions"])
    assert action in obs["legal_actions"]
    assert decision_info["method"] == "heuristic_hl"
    assert decision_info["mode"] == "random_seed"
    assert decision_info["score_breakdown"]["policy"] == "uniform_random"


def test_risk_score_higher_on_bad_board():
    env = TetrisEnv()
    obs = env.reset(seed=42)
    clean = risk_score(obs["board"])

    for _ in range(30):
        if not obs["legal_actions"]:
            break
        action = obs["legal_actions"][0]
        obs, _, done, _ = env.step(action)
        if done:
            break

    messy = risk_score(obs["board"])
    assert messy >= clean, f"risk should increase: {clean} -> {messy}"


def test_covered_holes_not_exceed_total_holes():
    env = TetrisEnv()
    obs = env.reset(seed=77)

    for _ in range(40):
        if not obs["legal_actions"]:
            break
        action = obs["legal_actions"][0]
        obs, _, done, _ = env.step(action)
        if done:
            break

    h = holes(obs["board"])
    ch = covered_holes(obs["board"])
    assert ch <= h, f"covered_holes ({ch}) > total holes ({h})"


def test_heuristic_hl_replay_determinism():
    """Two runs with same seed must produce identical actions."""
    seed = 12345

    def run_actions(s):
        env = TetrisEnv()
        obs = env.reset(seed=s)
        agent = HeuristicHLAgent(seed=s)
        actions = []
        for _ in range(30):
            if not obs["legal_actions"]:
                break
            result = agent.act(obs, obs["legal_actions"])
            action = result[0] if isinstance(result, tuple) else result
            actions.append(action)
            obs, _, done, _ = env.step(action)
            if done:
                break
        return actions

    a1 = run_actions(seed)
    a2 = run_actions(seed)
    assert a1 == a2, "replay determinism broken"


def test_risk_metrics_present_in_run_episode():
    from experiments.run_eval import run_episode

    result = run_episode("heuristic_hl", episode_seed=0, max_steps=30, run_name="test_regression")
    assert "final_risk" in result
    assert "max_risk" in result
    assert "risk_auc" in result
    assert "hole_creation_count" in result
    assert "covered_hole_creation_count" in result
    assert "worst_step_by_risk" in result


def test_replay_steps_have_metrics():
    from experiments.run_eval import run_episode

    result = run_episode("heuristic_hl", episode_seed=0, max_steps=5, run_name="test_metrics")
    steps = result["replay"]["steps"]
    for step in steps:
        assert "metrics_before" in step, f"step {step['step']} missing metrics_before"
        assert "metrics_after" in step, f"step {step['step']} missing metrics_after"
