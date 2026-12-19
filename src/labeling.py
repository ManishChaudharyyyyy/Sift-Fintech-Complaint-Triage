from pathlib import Path
from typing import Any, Dict, List, Optional
import yaml
import pandas as pd


def load_labeling_config(config_path: Optional[str] = None) -> Dict[str, Any]:
    """Load labeling rules and keyword configurations from YAML."""
    if config_path is None:
        config_path = str(Path(__file__).resolve().parent.parent / "configs" / "labeling.yaml")
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def _contains_any_keyword(text: str, keywords: List[str]) -> bool:
    """Check if any keyword in list is present in lowercased text."""
    if not isinstance(text, str) or not text:
        return False
    lower_text = text.lower()
    return any(kw.lower() in lower_text for kw in keywords)


def determine_severity(
    issue: str,
    sub_issue: str,
    narrative: str,
    company_response: str = "",
    config: Optional[Dict[str, Any]] = None,
) -> str:
    """Determine proxy severity level according to SPEC section 6.3:
    1. Critical if Issue or Sub-issue contains fraud/scam/unauthorized/identity theft/hacked;
       or narrative contains legal-threat words (lawyer, attorney, sue, legal action, court, police, regulator).
    2. Else High if Issue or Sub-issue contains not available when promised/funds not received/unable to access/frozen/account closed;
       or narrative indicates repeated occurrences.
    3. Else Medium if issue concerns fees/refunds/disputes/transaction problems.
    4. Else Low.
    5. Elevation: If company response is 'Closed with monetary relief', raise label by 1 level (max Critical).
    """
    if config is None:
        config = load_labeling_config()

    issue_str = f"{issue or ''} {sub_issue or ''}"
    narrative_str = narrative or ""

    crit_cfg = config.get("critical", {})
    high_cfg = config.get("high", {})
    med_cfg = config.get("medium", {})

    severity = "Low"

    # Step 1: Check Critical
    if _contains_any_keyword(issue_str, crit_cfg.get("issue_keywords", [])) or _contains_any_keyword(
        narrative_str, crit_cfg.get("narrative_keywords", [])
    ):
        severity = "Critical"
    # Step 2: Check High
    elif _contains_any_keyword(issue_str, high_cfg.get("issue_keywords", [])) or _contains_any_keyword(
        narrative_str, high_cfg.get("narrative_keywords", [])
    ):
        severity = "High"
    # Step 3: Check Medium
    elif _contains_any_keyword(issue_str, med_cfg.get("issue_keywords", [])):
        severity = "Medium"
    else:
        severity = "Low"

    # Step 5: Elevation rule
    elevation_cfg = config.get("elevation", {})
    if elevation_cfg.get("raise_on_monetary_relief", False):
        trigger = elevation_cfg.get("company_response_trigger", "closed with monetary relief").lower()
        if isinstance(company_response, str) and trigger in company_response.lower():
            ladder = ["Low", "Medium", "High", "Critical"]
            current_idx = ladder.index(severity)
            if current_idx < len(ladder) - 1:
                severity = ladder[current_idx + 1]

    return severity
