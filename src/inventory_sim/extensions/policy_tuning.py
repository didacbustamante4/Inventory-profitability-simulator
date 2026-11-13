from __future__ import annotations


def tune(thresholds: list[int], quantities: list[int], selection_runs: int,
         evaluation_runs: int, selection_seed: int, evaluation_seed: int):
    """Select the best grid point on selection runs and evaluate it on fresh runs."""
    raise NotImplementedError("tune")
