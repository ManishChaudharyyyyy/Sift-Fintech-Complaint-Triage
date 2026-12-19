from pathlib import Path
import pytest
import numpy as np
from src.train import build_feature_extractor, tune_c_parameter


def test_build_feature_extractor():
    extractor = build_feature_extractor()
    sample_texts = [
        "Mera account hack ho gaya aur 5000 rupaye chale gaye",
        "How can I download the monthly statement?",
    ]
    features = extractor.fit_transform(sample_texts)
    assert features.shape[0] == 2
    assert features.shape[1] > 10


def test_tune_c_parameter_smoke():
    X = [
        "unauthorized transaction fraud police",
        "account frozen cannot access funds",
        "wrong fee charged twice",
        "general question how to change profile",
    ] * 5
    y = np.array(["Critical", "High", "Medium", "Low"] * 5)
    weights = np.ones(len(X))

    best_c, scores = tune_c_parameter(X, y, weights, candidate_c_values=[0.5, 1.0], n_splits=2)
    assert best_c in [0.5, 1.0]
    assert len(scores) == 2
