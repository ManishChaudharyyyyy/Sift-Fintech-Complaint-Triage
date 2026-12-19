import os
import json
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple
import joblib

BASE_DIR = Path(__file__).resolve().parent.parent
os.environ["MPLCONFIGDIR"] = str(BASE_DIR / ".matplotlib_cache")

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import (
    confusion_matrix,
    f1_score,
    fbeta_score,
    precision_recall_curve,
    precision_recall_fscore_support,
    recall_score,
)

BASE_DIR = Path(__file__).resolve().parent.parent
PROCESSED_DIR = BASE_DIR / "data" / "processed"
MODELS_DIR = BASE_DIR / "models"
REPORTS_DIR = BASE_DIR / "reports"
MODEL_PATH = MODELS_DIR / "model.joblib"

CLASSES = ["Critical", "High", "Medium", "Low"]

# Cost weights matrix (Row: True, Column: Pred)
# Predicting Low for a true Critical is the worst mistake (Cost 50)
COST_MATRIX = {
    ("Critical", "Critical"): 0,
    ("Critical", "High"): 5,
    ("Critical", "Medium"): 20,
    ("Critical", "Low"): 50,
    ("High", "High"): 0,
    ("High", "Critical"): 2,
    ("High", "Medium"): 5,
    ("High", "Low"): 10,
    ("Medium", "Medium"): 0,
    ("Medium", "Low"): 2,
    ("Medium", "High"): 2,
    ("Medium", "Critical"): 2,
    ("Low", "Low"): 0,
    ("Low", "Medium"): 1,
    ("Low", "High"): 1,
    ("Low", "Critical"): 2,
}


def compute_cost_weighted_error(y_true: List[str], y_pred: List[str]) -> float:
    """Compute total cost-weighted error normalized by number of samples."""
    total_cost = sum(COST_MATRIX.get((t, p), 1) for t, p in zip(y_true, y_pred))
    return float(total_cost / max(1, len(y_true)))


def predict_with_threshold(probs: np.ndarray, classes: List[str], threshold: float) -> List[str]:
    """If P(Critical) >= threshold, predict Critical; otherwise argmax over other classes."""
    crit_idx = classes.index("Critical")
    preds = []
    for prob_row in probs:
        if prob_row[crit_idx] >= threshold:
            preds.append("Critical")
        else:
            # Mask out critical and pick argmax
            masked = prob_row.copy()
            masked[crit_idx] = -1.0
            best_idx = int(np.argmax(masked))
            preds.append(classes[best_idx])
    return preds


def tune_critical_threshold(
    model_bundle: Dict[str, Any],
    val_df: pd.DataFrame,
    min_recall: float = 0.95,
) -> Tuple[float, Dict[str, float]]:
    """Tune critical threshold t on validation set to achieve at least min_recall (95%)
    on Critical class across both overall validation and the Indian validation subset.
    """
    extractor = model_bundle["extractor"]
    clf = model_bundle["classifier"]
    classes = model_bundle["classes"]

    X_val = val_df["cleaned_text"].fillna("").tolist()
    y_val = val_df["severity"].tolist()

    X_val_trans = extractor.transform(X_val)
    probs = clf.predict_proba(X_val_trans)

    ind_mask = (val_df["source"] == "indian").values if "source" in val_df.columns else None

    # Search from 0.90 down to 0.10 in steps of 0.01
    thresholds = np.linspace(0.90, 0.10, 81)
    threshold_metrics = {}
    valid_candidates = []

    for t in thresholds:
        preds = predict_with_threshold(probs, classes, t)
        total_rec = float(recall_score(y_val, preds, labels=["Critical"], average=None, zero_division=0)[0])

        if ind_mask is not None and sum(ind_mask) > 0:
            y_ind = [y_val[i] for i in range(len(y_val)) if ind_mask[i]]
            p_ind = [preds[i] for i in range(len(preds)) if ind_mask[i]]
            ind_rec = float(recall_score(y_ind, p_ind, labels=["Critical"], average=None, zero_division=0)[0])
        else:
            ind_rec = total_rec

        macro_f1 = float(f1_score(y_val, preds, average="macro"))

        threshold_metrics[f"{t:.2f}"] = {
            "total_recall": total_rec,
            "indian_recall": ind_rec,
            "macro_f1": macro_f1,
        }

        # Candidate must meet min_recall on both total and Indian subset
        if total_rec >= min_recall and ind_rec >= min_recall:
            valid_candidates.append(float(t))

    if valid_candidates:
        best_t = float(max(valid_candidates))
    else:
        # Fallback to threshold giving highest Indian recall
        best_t = float(max(thresholds, key=lambda t: threshold_metrics[f"{t:.2f}"]["indian_recall"]))

    print(f"Optimal Critical threshold tuned on validation: t = {best_t:.2f} (Total Crit Recall: {threshold_metrics[f'{best_t:.2f}']['total_recall']:.4f}, Indian Crit Recall: {threshold_metrics[f'{best_t:.2f}']['indian_recall']:.4f})")
    return best_t, threshold_metrics


def keyword_baseline_predict(texts: List[str]) -> List[str]:
    """Simple keyword baseline rule classifier mentioned in Section 6.1 and 10."""
    crit_keywords = ["fraud", "scam", "unauthorized", "stolen", "hack", "hacked", "police", "lawyer", "attorney", "rbi", "court"]
    high_keywords = ["frozen", "locked", "blocked", "not received", "atke", "processing", "third time", "repeat", "delay", "decline"]
    med_keywords = ["fee", "charge", "refund", "cashback", "double", "discount", "gst"]

    preds = []
    for t in texts:
        tl = t.lower()
        if any(k in tl for k in crit_keywords):
            preds.append("Critical")
        elif any(k in tl for k in high_keywords):
            preds.append("High")
        elif any(k in tl for k in med_keywords):
            preds.append("Medium")
        else:
            preds.append("Low")
    return preds


def evaluate_dataset(
    model_bundle: Dict[str, Any],
    df: pd.DataFrame,
    threshold: float,
    dataset_name: str,
) -> Dict[str, Any]:
    """Evaluate model on a dataset and return full metrics dict."""
    extractor = model_bundle["extractor"]
    clf = model_bundle["classifier"]
    classes = model_bundle["classes"]

    X = df["cleaned_text"].fillna("").tolist()
    y_true = df["severity"].tolist()

    # Time prediction latency
    t0 = time.perf_counter()
    X_trans = extractor.transform(X)
    probs = clf.predict_proba(X_trans)
    y_pred = predict_with_threshold(probs, classes, threshold)
    latency_ms = (time.perf_counter() - t0) * 1000 / max(1, len(X))

    # Metrics per class
    precision, recall, f1, support = precision_recall_fscore_support(
        y_true, y_pred, labels=CLASSES, average=None, zero_division=0
    )

    per_class = {}
    for i, cls_name in enumerate(CLASSES):
        per_class[cls_name] = {
            "precision": round(float(precision[i]), 4),
            "recall": round(float(recall[i]), 4),
            "f1": round(float(f1[i]), 4),
            "support": int(support[i]),
        }

    macro_f1 = round(float(f1_score(y_true, y_pred, average="macro")), 4)

    # Critical F2 score
    y_true_crit_bin = [1 if y == "Critical" else 0 for y in y_true]
    y_pred_crit_bin = [1 if y == "Critical" else 0 for y in y_pred]
    crit_f2 = round(float(fbeta_score(y_true_crit_bin, y_pred_crit_bin, beta=2, zero_division=0)), 4)

    # Cost-weighted error
    cost_error = round(compute_cost_weighted_error(y_true, y_pred), 4)

    # Confusion matrix
    cm = confusion_matrix(y_true, y_pred, labels=CLASSES)

    return {
        "dataset_name": dataset_name,
        "sample_count": len(df),
        "critical_recall": per_class["Critical"]["recall"],
        "critical_precision": per_class["Critical"]["precision"],
        "critical_f1": per_class["Critical"]["f1"],
        "critical_f2": crit_f2,
        "macro_f1": macro_f1,
        "cost_weighted_error": cost_error,
        "latency_ms_per_complaint": round(latency_ms, 2),
        "per_class": per_class,
        "confusion_matrix": cm.tolist(),
        "classes": CLASSES,
    }


def plot_confusion_matrix(cm_data: List[List[int]], classes: List[str], title: str, save_path: Path):
    """Plot and save confusion matrix with annotations."""
    cm = np.array(cm_data)
    fig, ax = plt.subplots(figsize=(6, 5), dpi=150)
    im = ax.imshow(cm, interpolation="nearest", cmap=plt.cm.Blues)
    ax.figure.colorbar(im, ax=ax)

    ax.set(
        xticks=np.arange(cm.shape[1]),
        yticks=np.arange(cm.shape[0]),
        xticklabels=classes,
        yticklabels=classes,
        title=title,
        ylabel="True Severity",
        xlabel="Predicted Severity",
    )

    thresh = cm.max() / 2.0
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            ax.text(
                j, i, format(cm[i, j], "d"),
                ha="center", va="center",
                color="white" if cm[i, j] > thresh else "black",
            )
    fig.tight_layout()
    plt.savefig(save_path)
    plt.close()


def plot_precision_recall_curve(
    y_true: List[str],
    crit_probs: np.ndarray,
    save_path: Path,
):
    """Plot and save Critical class Precision-Recall curve."""
    y_bin = [1 if y == "Critical" else 0 for y in y_true]
    precision, recall, _ = precision_recall_curve(y_bin, crit_probs)

    fig, ax = plt.subplots(figsize=(7, 5), dpi=150)
    ax.plot(recall, precision, color="#EF4444", lw=2, label="Critical Class P-R Curve")
    ax.axhline(y=0.95, color="gray", linestyle="--", alpha=0.6, label="95% Precision Guide")
    ax.axvline(x=0.95, color="#10B981", linestyle="--", alpha=0.8, label="Target 95% Recall")
    ax.set_xlabel("Recall")
    ax.set_ylabel("Precision")
    ax.set_title("Critical Severity Precision-Recall Curve")
    ax.set_xlim([0.0, 1.05])
    ax.set_ylim([0.0, 1.05])
    ax.grid(True, alpha=0.3)
    ax.legend(loc="lower left")
    fig.tight_layout()
    plt.savefig(save_path)
    plt.close()


def run_evaluation() -> Dict[str, Any]:
    """Execute Phase 3 evaluation pipeline and save reports/."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    if not MODEL_PATH.exists():
        raise FileNotFoundError(f"Model bundle not found at {MODEL_PATH}")

    model_bundle = joblib.load(MODEL_PATH)

    val_df = pd.read_csv(PROCESSED_DIR / "val.csv")
    test_cfpb = pd.read_csv(PROCESSED_DIR / "test_cfpb.csv")
    test_indian = pd.read_csv(PROCESSED_DIR / "test_indian.csv")
    test_all = pd.read_csv(PROCESSED_DIR / "test_all.csv")

    # Step 1: Tune Critical threshold on validation
    best_t, _ = tune_critical_threshold(model_bundle, val_df, min_recall=0.95)

    # Save best threshold into bundle
    model_bundle["critical_threshold"] = best_t
    joblib.dump(model_bundle, MODEL_PATH)

    # Step 2: Evaluate on CFPB Test
    cfpb_eval = evaluate_dataset(model_bundle, test_cfpb, best_t, "CFPB-Test")

    # Step 3: Evaluate on Indian Test
    indian_eval = evaluate_dataset(model_bundle, test_indian, best_t, "Indian-Test")

    # Language breakdown for Indian Test (SPEC section 10)
    indian_eng = test_indian[test_indian["language"] == "english"]
    indian_hing = test_indian[test_indian["language"] == "hinglish"]
    indian_eng_eval = evaluate_dataset(model_bundle, indian_eng, best_t, "Indian-Test-English")
    indian_hing_eval = evaluate_dataset(model_bundle, indian_hing, best_t, "Indian-Test-Hinglish")

    # Combined test set
    all_eval = evaluate_dataset(model_bundle, test_all, best_t, "All-Test-Combined")

    # Baseline comparison: Keyword rules only (SPEC section 10)
    keyword_start = time.perf_counter()
    kw_preds = keyword_baseline_predict(test_all["raw_text"].tolist())
    keyword_latency_ms = (
        (time.perf_counter() - keyword_start) * 1000 / max(1, len(test_all))
    )
    kw_macro_f1 = round(float(f1_score(test_all["severity"], kw_preds, average="macro")), 4)
    kw_prec, kw_rec, _, _ = precision_recall_fscore_support(
        test_all["severity"], kw_preds, labels=["Critical"], average=None, zero_division=0
    )

    comparison_table = [
        {
            "model": "Keyword Rules Only",
            "critical_recall": round(float(kw_rec[0]), 4),
            "macro_f1": kw_macro_f1,
            "latency_ms_per_complaint": round(keyword_latency_ms, 4),
        },
        {
            "model": "Sift Baseline (TF-IDF + LR)",
            "critical_recall": all_eval["critical_recall"],
            "macro_f1": all_eval["macro_f1"],
            "latency_ms_per_complaint": all_eval["latency_ms_per_complaint"],
        },
    ]

    # Save metrics.json
    results = {
        "critical_threshold": best_t,
        "evaluation_timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "cfpb_test": cfpb_eval,
        "indian_test": indian_eval,
        "indian_test_english": indian_eng_eval,
        "indian_test_hinglish": indian_hing_eval,
        "combined_test": all_eval,
        "comparison_table": comparison_table,
    }

    with open(REPORTS_DIR / "metrics.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    # Plots
    plot_confusion_matrix(cfpb_eval["confusion_matrix"], CLASSES, "CFPB Test Confusion Matrix", REPORTS_DIR / "confusion_matrix_cfpb.png")
    plot_confusion_matrix(indian_eval["confusion_matrix"], CLASSES, "Indian Test Confusion Matrix", REPORTS_DIR / "confusion_matrix_indian.png")
    plot_confusion_matrix(all_eval["confusion_matrix"], CLASSES, "All Test Confusion Matrix", REPORTS_DIR / "confusion_matrix_all.png")

    # P-R Curve
    X_all_trans = model_bundle["extractor"].transform(test_all["cleaned_text"].fillna("").tolist())
    probs_all = model_bundle["classifier"].predict_proba(X_all_trans)
    crit_col = model_bundle["classes"].index("Critical")
    plot_precision_recall_curve(test_all["severity"].tolist(), probs_all[:, crit_col], REPORTS_DIR / "precision_recall_curve_critical.png")

    print("\n=======================================================")
    print("                PHASE 3 EVALUATION REPORT              ")
    print("=======================================================")
    print(f"Critical Decision Threshold (t): {best_t:.2f}")
    print(f"\n[CFPB Test Set] (N={cfpb_eval['sample_count']}):")
    print(f"  Critical Recall: {cfpb_eval['critical_recall']*100:.2f}% (Target: >=95%)")
    print(f"  Critical Precision: {cfpb_eval['critical_precision']*100:.2f}%")
    print(f"  Critical F2 Score: {cfpb_eval['critical_f2']:.4f}")
    print(f"  Macro-F1: {cfpb_eval['macro_f1']:.4f}")
    print(f"  Cost-Weighted Error: {cfpb_eval['cost_weighted_error']:.4f}")

    print(f"\n[Indian Test Set] (N={indian_eval['sample_count']}):")
    print(f"  Critical Recall: {indian_eval['critical_recall']*100:.2f}% (Target: >=95%)")
    print(f"  Critical Precision: {indian_eval['critical_precision']*100:.2f}%")
    print(f"  Macro-F1: {indian_eval['macro_f1']:.4f}")
    print(f"  English Sub-recall: {indian_eng_eval['critical_recall']*100:.2f}%")
    print(f"  Hinglish Sub-recall: {indian_hing_eval['critical_recall']*100:.2f}%")

    print("\n[Comparison Table (Test Sets)]:")
    for row in comparison_table:
        print(f"  {row['model']:<30} | Crit Recall: {row['critical_recall']*100:.1f}% | Macro-F1: {row['macro_f1']:.4f} | Latency: {row['latency_ms_per_complaint']:.4f}ms/complaint")

    return results


if __name__ == "__main__":
    run_evaluation()
