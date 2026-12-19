import pytest
import pandas as pd
from src.data import load_indian_dataset, generate_synthetic_cfpb_benchmark, create_splits


def test_load_indian_dataset():
    df = load_indian_dataset()
    assert len(df) == 242
    assert "cleaned_text" in df.columns
    assert "severity" in df.columns
    assert "language" in df.columns
    assert set(df["severity"].unique()) == {"Critical", "High", "Medium", "Low"}


def test_generate_synthetic_cfpb_benchmark():
    df = generate_synthetic_cfpb_benchmark(target_per_class=50)
    assert len(df) >= 200
    assert "severity" in df.columns
    assert "raw_text" in df.columns
    assert "cleaned_text" in df.columns


def test_create_splits_no_overlap():
    indian_df = load_indian_dataset()
    cfpb_df = generate_synthetic_cfpb_benchmark(target_per_class=50)

    train_df, val_df, test_cfpb, test_indian = create_splits(cfpb_df, indian_df)

    # Check weights
    assert (train_df[train_df["source"] == "indian"]["weight"] == 3.0).all()
    assert (train_df[train_df["source"] == "cfpb"]["weight"] == 1.0).all()

    # Check zero overlap between train, val, test on cleaned_text
    train_texts = set(train_df["cleaned_text"])
    val_texts = set(val_df["cleaned_text"])
    test_cfpb_texts = set(test_cfpb["cleaned_text"])
    test_indian_texts = set(test_indian["cleaned_text"])

    # Overlaps within the same source dataset must be empty
    assert len(train_texts.intersection(val_texts)) == 0
    assert len(train_texts.intersection(test_cfpb_texts)) == 0
    assert len(train_texts.intersection(test_indian_texts)) == 0
    assert len(val_texts.intersection(test_indian_texts)) == 0
