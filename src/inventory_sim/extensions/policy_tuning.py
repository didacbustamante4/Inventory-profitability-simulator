from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

import numpy as np

Candidate = tuple[int, int]


@dataclass(frozen=True)
class TuningResult:
    best: Candidate
    selection_means: dict[Candidate, float]
    evaluation_mean: float


def tune(candidates: Sequence[Candidate],
         operating_result: Callable[[Candidate, np.ndarray], float],
         means: np.ndarray, days: int, selection_runs: int, evaluation_runs: int,
         selection_seed: int, evaluation_seed: int) -> TuningResult:
    """Select the best (threshold, quantity) on selection runs and score it on fresh runs.

    operating_result(candidate, demand) simulates one candidate on one demand array. Each run
    draws its own demand, shared by every candidate in that run.
    """
    raise NotImplementedError("tune")
