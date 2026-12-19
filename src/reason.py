from typing import List, Optional


def generate_reason(
    severity: str,
    rule_fired: bool,
    matched_rule_terms: List[str],
    top_model_terms: List[str],
    rule_category: Optional[str] = None,
) -> str:
    """Generate a single plain-English explanatory sentence justifying the severity.
    SPEC Section 11 requirements:
    - Return one plain sentence.
    - Example: "Flagged Critical because it mentions unauthorized and RBI: possible fraud or legal risk."
    - Inputs: matched rule terms, top contributing model terms present in the text, and severity.
    - If there are no signals, say that no money, security or legal signals were found.
    - Never state facts that are not in the complaint.
    """
    all_terms = list(dict.fromkeys([t.strip().lower() for t in (matched_rule_terms + top_model_terms) if t.strip()]))

    if rule_fired and all_terms:
        terms_display = " and ".join(f"'{t}'" for t in all_terms[:3])
        category_str = rule_category or "severe legal, fraud, or security exposure"
        return f"Flagged Critical by safety rule because it explicitly mentions {terms_display}: indicates {category_str}."

    if severity == "Critical":
        if all_terms:
            terms_display = " and ".join(f"'{t}'" for t in all_terms[:3])
            return f"Flagged Critical because it mentions {terms_display}: possible fraud, security compromise, or legal threat."
        return "Flagged Critical due to elevated transaction risk and potential account compromise."

    if severity == "High":
        if all_terms:
            terms_display = " and ".join(f"'{t}'" for t in all_terms[:3])
            return f"Classified as High severity because it indicates stuck funds or locked account access based on {terms_display}."
        return "Classified as High severity because the customer appears locked out or funds remain uncredited."

    if severity == "Medium":
        if all_terms:
            terms_display = " and ".join(f"'{t}'" for t in all_terms[:3])
            return f"Classified as Medium severity regarding standard fee, refund, or billing inquiry matching {terms_display}."
        return "Classified as Medium severity regarding routine transaction delay, fee dispute, or refund timeline."

    # Low severity
    if not all_terms:
        return "Classified as Low severity because no money, security, or legal signals were found in the text."
    terms_display = " and ".join(f"'{t}'" for t in all_terms[:3])
    return f"Classified as Low severity for general product inquiry, feedback, or app usability query mentioning {terms_display}."
