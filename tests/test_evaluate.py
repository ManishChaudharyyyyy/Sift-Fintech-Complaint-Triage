import pytest
from src.evaluate import compute_cost_weighted_error, predict_with_threshold, keyword_baseline_predict
import numpy as np


def test_compute_cost_weighted_error():
    # Predicting Low for true Critical costs 50
    cost = compute_cost_weighted_error(["Critical"], ["Low"])
    assert cost == 50.0

    # Perfect predictions cost 0
    cost_perfect = compute_cost_weighted_error(["Critical", "Low"], ["Critical", "Low"])
    assert cost_perfect == 0.0


def test_predict_with_threshold():
    classes = ["Critical", "High", "Medium", "Low"]
    probs = np.array([
        [0.45, 0.40, 0.10, 0.05],  # Critical prob is 0.45
        [0.10, 0.60, 0.20, 0.10],  # Critical prob is 0.10, High is 0.60
    ])

    # With t=0.40, sample 1 is Critical
    preds_low_t = predict_with_threshold(probs, classes, threshold=0.40)
    assert preds_low_t == ["Critical", "High"]

    # With t=0.50, sample 1 falls back to next highest (High)
    preds_high_t = predict_with_threshold(probs, classes, threshold=0.50)
    assert preds_high_t == ["High", "High"]


def test_keyword_baseline_predict():
    texts = [
        "Unauthorized fraud on my account, calling the police",
        "How can I download the statement",
    ]
    preds = keyword_baseline_predict(texts)
    assert preds == ["Critical", "Low"]
