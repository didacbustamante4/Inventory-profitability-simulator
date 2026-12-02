from inventory_sim.config import load_config
from inventory_sim.extensions import policy_tuning


def test_order_up_to_can_win_and_uses_shared_selection_paths(
        repo, catalogue_and_means, monkeypatch):
    config = load_config(repo / "config" / "policy_tuning.toml")
    products, means = catalogue_and_means
    seen_paths = []

    def score_candidate(config, products, demand, policy):
        seen_paths.append(demand.tobytes())
        if policy.name == "order_up_to" and policy.params() == {"threshold": 20, "target": 60}:
            return 1
        return 0

    monkeypatch.setattr(policy_tuning, "_shop_operating_result", score_candidate)
    result = policy_tuning.run_policy_tuning(config, products, means)

    assert result.selected.policy.name == "order_up_to"
    assert result.selected.policy.params() == {"threshold": 20, "target": 60}
    assert len(result.selection_scores) == 18
    for candidate in range(1, 18):
        assert seen_paths[candidate * 20:(candidate + 1) * 20] == seen_paths[:20]
    assert all(score.selected_cents == score.benchmark_cents
               for score in result.evaluation_scores)
    assert result.runs[2].scenario == "evaluation_01_selected"
    assert result.runs[3].scenario == "evaluation_01_benchmark"


def test_exact_selection_tie_prefers_existing_benchmark(
        repo, catalogue_and_means, monkeypatch):
    config = load_config(repo / "config" / "policy_tuning.toml")
    products, means = catalogue_and_means

    def equal_score(config, products, demand, policy):
        return 0

    monkeypatch.setattr(policy_tuning, "_shop_operating_result", equal_score)
    result = policy_tuning.run_policy_tuning(config, products, means)

    assert result.selected.policy.name == "order_up_to"
    assert result.selected.policy.params() == {"threshold": 20, "target": 60}
    assert all(score.selected_cents == score.benchmark_cents
               for score in result.evaluation_scores)
