"""Bias-corrected failure prevalence for a monitoring period."""

from __future__ import annotations

from typing import Any, Sequence

import numpy as np


def corrected_mode_prevalence(
    sample_preds: Sequence[int],
    test_labels: Sequence[int],
    test_preds: Sequence[int],
    confidence: float = 0.95,
    bootstrap_iterations: int = 20000,
    seed: int | None = 7,
) -> dict[str, Any]:
    """Bias-corrected live prevalence for one mode from sampled verdicts.

    The contract, precisely:

      1. ``raw`` is the uncorrected flag rate: ``mean(sample_preds)``.
      2. Compute the frozen judge's failure sensitivity and pass specificity
         from ``test_labels`` and ``test_preds``. Both use the monitoring
         convention that 1 means a failure is present. Failure sensitivity is
         the flagged fraction of human-labeled failures. Pass specificity is
         the unflagged fraction of human-labeled passes.
      3. Compute the Rogan-Gladen point estimate, then resample the held-out
         records and sampled predictions to obtain a percentile-bootstrap
         interval. Use a seeded NumPy generator so the committed result is
         reproducible.
      4. Resample the monitoring predictions and the paired held-out records
         independently with replacement. Keep their original sample sizes.
         Discard a draw if the correction cannot be computed. Clamp each
         retained estimate to [0, 1], then take the percentile interval.
         Raise ``ValueError`` if no replicate is valid.

    Args:
        sample_preds: the judge's 0/1 verdicts over the UNIFORM BASE sample
            only (never the risk strata; they are biased toward failure by
            design).
        test_labels: human labels for the frozen Homework 5 judge's test
            split.
        test_preds: the frozen judge's predictions on that test split.
        confidence: interval confidence level.
        bootstrap_iterations: number of percentile-bootstrap replicates.
        seed: numpy seed for a reproducible interval; None leaves the RNG
            untouched.

    Returns:
        {"raw", "corrected", "ci_low", "ci_high", "confidence",
         "failure_sensitivity", "pass_specificity", "n_sample"}
        with "corrected" clamped to [0, 1] and rates rounded to 4 places.

    Raises:
        ValueError: if an input is empty, the held-out inputs have different
            lengths, a value is not 0 or 1, a class is absent, the judge is
            missing a usable correction, or no bootstrap replicate is valid.
    """
    if not sample_preds or not test_labels or not test_preds:
        raise ValueError("prediction and test inputs must not be empty")
    if len(test_labels) != len(test_preds):
        raise ValueError("test labels and predictions need equal lengths")
    if not 0 < confidence < 1 or bootstrap_iterations < 1:
        raise ValueError("invalid confidence or bootstrap_iterations")
    if any(value not in (0, 1) for values in (sample_preds, test_labels, test_preds) for value in values):
        raise ValueError("all labels and predictions must be 0 or 1")

    sample = np.asarray(sample_preds, dtype=int)
    labels = np.asarray(test_labels, dtype=int)
    predictions = np.asarray(test_preds, dtype=int)

    def rates(human: np.ndarray, judged: np.ndarray) -> tuple[float, float] | None:
        failures = human == 1
        passes = human == 0
        if not failures.any() or not passes.any():
            return None
        sensitivity = float(np.mean(judged[failures] == 1))
        specificity = float(np.mean(judged[passes] == 0))
        if sensitivity + specificity <= 1:
            return None
        return sensitivity, specificity

    measured = rates(labels, predictions)
    if measured is None:
        raise ValueError("held-out test data has no usable judge correction")
    sensitivity, specificity = measured

    def corrected(raw: float, sens: float, spec: float) -> float:
        return float(np.clip((raw + spec - 1) / (sens + spec - 1), 0, 1))

    raw = float(sample.mean())
    estimate = corrected(raw, sensitivity, specificity)
    generator = np.random.default_rng(seed)
    replicates: list[float] = []
    for _ in range(bootstrap_iterations):
        sampled = sample[generator.integers(len(sample), size=len(sample))]
        indices = generator.integers(len(labels), size=len(labels))
        bootstrap_rates = rates(labels[indices], predictions[indices])
        if bootstrap_rates is not None:
            replicates.append(corrected(float(sampled.mean()), *bootstrap_rates))
    if not replicates:
        raise ValueError("no valid bootstrap replicates")
    alpha = (1 - confidence) / 2
    low, high = np.quantile(replicates, [alpha, 1 - alpha])
    return {
        "raw": round(raw, 4),
        "corrected": round(estimate, 4),
        "ci_low": round(float(low), 4),
        "ci_high": round(float(high), 4),
        "confidence": confidence,
        "failure_sensitivity": round(sensitivity, 4),
        "pass_specificity": round(specificity, 4),
        "n_sample": len(sample),
    }
