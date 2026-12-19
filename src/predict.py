import re
from pathlib import Path
from typing import Any, Dict, List, Optional
import joblib
import numpy as np
import yaml

from src.clean import clean_text
from src.reason import generate_reason
from src.rules import check_hard_rules

BASE_DIR = Path(__file__).resolve().parent.parent
MODEL_PATH = BASE_DIR / "models" / "model.joblib"
AUTOMATION_CONFIG_PATH = BASE_DIR / "configs" / "automation.yaml"

# Global cached bundle
_MODEL_BUNDLE = None
_AUTOMATION_CONFIG = None


def get_model_bundle() -> Dict[str, Any]:
    """Load and cache model bundle."""
    global _MODEL_BUNDLE
    if _MODEL_BUNDLE is None:
        if not MODEL_PATH.exists():
            raise FileNotFoundError(f"Model file not found at {MODEL_PATH}. Run training first.")
        _MODEL_BUNDLE = joblib.load(MODEL_PATH)
    return _MODEL_BUNDLE


def get_automation_config() -> Dict[str, Any]:
    """Load and cache automation config."""
    global _AUTOMATION_CONFIG
    if _AUTOMATION_CONFIG is None:
        with open(AUTOMATION_CONFIG_PATH, "r", encoding="utf-8") as f:
            _AUTOMATION_CONFIG = yaml.safe_load(f)
    return _AUTOMATION_CONFIG


def extract_present_model_terms(text: str, class_top_terms: List[tuple], max_terms: int = 3) -> List[str]:
    """Find which top model coefficient terms are actually present in the complaint text."""
    lower_text = text.lower()
    found_terms = []
    for term, _ in class_top_terms:
        # Avoid single-letter fragments
        if len(term) < 3:
            continue
        # Check whole word / substring boundary
        pattern = re.compile(rf"\b{re.escape(term)}\b", re.IGNORECASE)
        if pattern.search(lower_text) or term in lower_text:
            if term not in found_terms:
                found_terms.append(term)
        if len(found_terms) >= max_terms:
            break
    return found_terms


def predict_complaint(text: str) -> Dict[str, Any]:
    """Full triage prediction pipeline:
    1. Validate input text (max 2,000 characters).
    2. Clean complaint text.
    3. Check hard escalation rules (forces Critical if rule matches).
    4. Compute model class probabilities via TF-IDF + LogisticRegression.
    5. Apply tuned Critical threshold.
    6. Safety Gate: checks low confidence (< 0.60) or close top-2 margin (< 0.15).
    7. Generate one-line explanatory reason.
    8. Assign SLA and routing.
    """
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Complaint text must be a non-empty string.")
    if len(text) > 2000:
        raise ValueError("Complaint text exceeds maximum allowed length of 2,000 characters.")

    cleaned = clean_text(text)
    bundle = get_model_bundle()
    auto_config = get_automation_config()

    extractor = bundle["extractor"]
    classifier = bundle["classifier"]
    classes = bundle["classes"]
    crit_threshold = bundle.get("critical_threshold", 0.32)
    top_terms_map = bundle.get("top_terms", {})
    model_version = bundle.get("model_version", "1.0.0")

    # Step 1: Check hard rules
    rule_fired, rule_name, matched_rule_terms, rule_category = check_hard_rules(text)

    # Step 2: Model inference
    X_trans = extractor.transform([cleaned])
    probs = classifier.predict_proba(X_trans)[0]

    prob_dict = {cls: round(float(probs[idx]), 4) for idx, cls in enumerate(classes)}

    # Model predicted severity before hard rule override
    crit_idx = classes.index("Critical")
    if probs[crit_idx] >= crit_threshold:
        model_severity = "Critical"
    else:
        # Argmax over other classes
        masked = probs.copy()
        masked[crit_idx] = -1.0
        model_severity = classes[int(np.argmax(masked))]

    # Safety Gate checks
    sorted_probs = sorted(probs, reverse=True)
    confidence = float(sorted_probs[0])
    top_two_margin = float(sorted_probs[0] - sorted_probs[1]) if len(sorted_probs) > 1 else 1.0

    safety_rules = auto_config.get("safety_gates", {})
    min_confidence = safety_rules.get("confidence_threshold", 0.60)
    min_margin = safety_rules.get("top_two_margin_threshold", 0.15)

    needs_review = False
    if confidence < min_confidence or top_two_margin < min_margin:
        needs_review = True

    # Final severity: Hard rule overrides model to Critical
    if rule_fired:
        final_severity = "Critical"
    else:
        final_severity = model_severity

    # Extract model terms present in text
    class_top_terms = top_terms_map.get(final_severity, [])
    present_model_terms = extract_present_model_terms(text, class_top_terms, max_terms=3)

    # Reason generation
    reason = generate_reason(
        severity=final_severity,
        rule_fired=rule_fired,
        matched_rule_terms=matched_rule_terms,
        top_model_terms=present_model_terms,
        rule_category=rule_category,
    )

    # Routing & SLA from automation config
    rule_entry = auto_config.get("rules", {}).get(final_severity, {})
    route_to = rule_entry.get("route_to", "General Support")
    sla_hours = rule_entry.get("sla_hours", 24)

    return {
        "text": text,
        "cleaned_text": cleaned,
        "severity": final_severity,
        "model_severity": model_severity,
        "confidence": round(confidence, 4),
        "probabilities": prob_dict,
        "needs_review": needs_review,
        "rule_fired": rule_fired,
        "rule_name": rule_name,
        "trigger_terms": matched_rule_terms,
        "model_terms": present_model_terms,
        "reason": reason,
        "route_to": route_to,
        "sla_hours": sla_hours,
        "model_version": model_version,
    }
