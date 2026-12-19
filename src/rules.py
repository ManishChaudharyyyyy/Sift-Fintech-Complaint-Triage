import re
from typing import Dict, List, Optional, Tuple

# Compiled regex patterns for hard escalation rules (SPEC section 5 and 7)
RULES_DEFINITIONS = [
    (
        "legal_regulatory_threat",
        re.compile(
            r"\b(rbi|ombudsman|npci|police|fir|lawyer|vakil|advocate|attorney|court|consumer court|cyber crime|legal action|sue|court notice)\b",
            re.IGNORECASE,
        ),
        "legal or regulatory threat",
    ),
    (
        "fraud_or_scam",
        re.compile(
            r"\b(fraud|scam|scammer|phishing|dhokha|chori|stolen funds|fake support|fake qr)\b",
            re.IGNORECASE,
        ),
        "confirmed fraud or scam report",
    ),
    (
        "unauthorized_access_or_takeover",
        re.compile(
            r"\b(unauthorized|unauthorised|account takeover|hacked|hack ho gaya|sim swap|screen sharing|screen share app|data leak|data breach|privacy breach|without my consent|bina meri permission|bina otp)\b",
            re.IGNORECASE,
        ),
        "unauthorized transaction or account compromise",
    ),
]


def check_hard_rules(text: str) -> Tuple[bool, Optional[str], List[str], Optional[str]]:
    """Evaluate text against hard escalation rules.
    Forces severity to Critical on clear fraud, legal, and security terms as a recall safety net.

    Returns:
        (rule_fired, rule_name, matched_terms, reason_category)
    """
    if not isinstance(text, str) or not text.strip():
        return False, None, [], None

    matched_all_terms = []
    fired_rule_name = None
    fired_category = None

    for rule_name, pattern, category in RULES_DEFINITIONS:
        matches = pattern.findall(text)
        if matches:
            if fired_rule_name is None:
                fired_rule_name = rule_name
                fired_category = category
            # Deduplicate matched terms while preserving case
            for m in matches:
                clean_m = m.lower().strip()
                if clean_m not in matched_all_terms:
                    matched_all_terms.append(clean_m)

    if fired_rule_name is not None:
        return True, fired_rule_name, matched_all_terms, fired_category

    return False, None, [], None
