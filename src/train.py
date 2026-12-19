from pathlib import Path
from typing import Dict, List, Tuple
import joblib
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import FeatureUnion, Pipeline

BASE_DIR = Path(__file__).resolve().parent.parent
PROCESSED_DIR = BASE_DIR / "data" / "processed"
MODELS_DIR = BASE_DIR / "models"
MODEL_PATH = MODELS_DIR / "model.joblib"


def build_feature_extractor() -> FeatureUnion:
    """Build feature union combining word TF-IDF and character n-grams according to SPEC section 10:
    - word TF-IDF: 1 to 2 grams, sublinear tf
    - character n-grams: 3 to 5 grams, char_wb (captures Hinglish spelling variants)
    """
    word_vectorizer = TfidfVectorizer(
        ngram_range=(1, 2),
        sublinear_tf=True,
        min_df=1,
        max_features=15000,
    )
    char_vectorizer = TfidfVectorizer(
        ngram_range=(3, 5),
        analyzer="char_wb",
        min_df=1,
        max_features=25000,
    )
    return FeatureUnion(
        transformer_list=[
            ("word", word_vectorizer),
            ("char", char_vectorizer),
        ]
    )


def tune_c_parameter(
    X_train: List[str],
    y_train: np.ndarray,
    sample_weights: np.ndarray,
    candidate_c_values: List[float] = [0.1, 0.5, 1.0, 2.0, 5.0, 10.0],
    n_splits: int = 5,
    random_seed: int = 42,
) -> Tuple[float, Dict[float, float]]:
    """Choose C parameter by 5-fold stratified cross-validation on macro-F1 (SPEC section 10)."""
    skf = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=random_seed)
    cv_scores = {}

    print(f"Tuning LogisticRegression C over {candidate_c_values} using {n_splits}-fold Stratified CV (macro-F1)...")

    for c_val in candidate_c_values:
        fold_scores = []
        for train_idx, val_idx in skf.split(X_train, y_train):
            X_fold_train = [X_train[i] for i in train_idx]
            y_fold_train = y_train[train_idx]
            w_fold_train = sample_weights[train_idx]

            X_fold_val = [X_train[i] for i in val_idx]
            y_fold_val = y_train[val_idx]

            # Fit feature union + model
            extractor = build_feature_extractor()
            X_feat_train = extractor.fit_transform(X_fold_train)
            X_feat_val = extractor.transform(X_fold_val)

            clf = LogisticRegression(
                C=c_val,
                class_weight="balanced",
                max_iter=1000,
                random_state=random_seed,
                solver="lbfgs",
            )
            clf.fit(X_feat_train, y_fold_train, sample_weight=w_fold_train)
            preds = clf.predict(X_feat_val)

            fold_f1 = f1_score(y_fold_val, preds, average="macro")
            fold_scores.append(fold_f1)

        mean_f1 = float(np.mean(fold_scores))
        cv_scores[c_val] = mean_f1
        print(f"  C={c_val:4.1f} -> Mean Macro-F1 = {mean_f1:.4f}")

    best_c = max(cv_scores, key=cv_scores.get)
    print(f"Selected Best C={best_c} with Macro-F1 = {cv_scores[best_c]:.4f}")
    return best_c, cv_scores


def extract_top_terms_per_class(
    feature_union: FeatureUnion,
    classifier: LogisticRegression,
    top_n: int = 25,
) -> Dict[str, List[Tuple[str, float]]]:
    """Extract top positive terms per class from the coefficients for explainability."""
    feature_names = feature_union.get_feature_names_out()
    classes = classifier.classes_
    top_terms = {}

    for idx, class_name in enumerate(classes):
        coefs = classifier.coef_[idx]
        top_indices = np.argsort(coefs)[::-1][:top_n]
        terms = [(feature_names[i].split("__", 1)[-1], float(coefs[i])) for i in top_indices]
        top_terms[class_name] = terms

    return top_terms


def train_model() -> Dict[str, any]:
    """Train baseline classifier, tune C, fit on full training set, and save to models/model.joblib."""
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    train_path = PROCESSED_DIR / "train.csv"
    if not train_path.exists():
        raise FileNotFoundError(f"Processed training file not found at {train_path}")

    df_train = pd.read_csv(train_path)
    X_train = df_train["cleaned_text"].fillna("").tolist()
    y_train = df_train["severity"].values
    sample_weights = df_train["weight"].values.astype(float)

    # Cross-validation for best C
    best_c, cv_scores = tune_c_parameter(X_train, y_train, sample_weights)

    # Train final model pipeline on entire train set
    print("Fitting final pipeline on full training set...")
    extractor = build_feature_extractor()
    X_train_transformed = extractor.fit_transform(X_train)

    clf = LogisticRegression(
        C=best_c,
        class_weight="balanced",
        max_iter=1000,
        random_state=42,
        solver="lbfgs",
    )
    clf.fit(X_train_transformed, y_train, sample_weight=sample_weights)

    # Extract explainability terms
    top_terms = extract_top_terms_per_class(extractor, clf, top_n=25)

    model_bundle = {
        "extractor": extractor,
        "classifier": clf,
        "classes": clf.classes_.tolist(),
        "best_c": best_c,
        "cv_scores": cv_scores,
        "top_terms": top_terms,
        "model_version": "1.0.0-baseline-tfidf-lr",
    }

    joblib.dump(model_bundle, MODEL_PATH)
    print(f"Model successfully saved to {MODEL_PATH} ({MODEL_PATH.stat().st_size / 1024:.1f} KB)")

    print("\nTop 5 positive terms per class from coefficients:")
    for cls_name, terms in top_terms.items():
        terms_str = ", ".join([f"{term} ({w:+.2f})" for term, w in terms[:5]])
        print(f"  {cls_name:8s}: {terms_str}")

    return model_bundle


if __name__ == "__main__":
    train_model()
