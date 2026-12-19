import pytest
from src.labeling import determine_severity


def test_critical_by_fraud_issue():
    sev = determine_severity(
        issue="Fraud or scam",
        sub_issue="",
        narrative="I saw an unknown charge.",
        company_response="Closed with explanation",
    )
    assert sev == "Critical"


def test_critical_by_legal_threat_narrative():
    sev = determine_severity(
        issue="Managing account",
        sub_issue="",
        narrative="If not refunded I will contact my lawyer and the police.",
        company_response="Closed with explanation",
    )
    assert sev == "Critical"


def test_high_by_frozen_account():
    sev = determine_severity(
        issue="Account frozen",
        sub_issue="",
        narrative="I cannot access my funds to pay rent.",
        company_response="In progress",
    )
    assert sev == "High"


def test_medium_by_fee_dispute():
    sev = determine_severity(
        issue="Problem with a fee",
        sub_issue="Late fee",
        narrative="I was charged an unexpected late fee.",
        company_response="Closed with explanation",
    )
    assert sev == "Medium"


def test_low_default():
    sev = determine_severity(
        issue="General query",
        sub_issue="Information request",
        narrative="Where can I view monthly statement?",
        company_response="Closed with explanation",
    )
    assert sev == "Low"


def test_elevation_on_monetary_relief():
    # A Low severity complaint elevated to Medium if closed with monetary relief
    sev = determine_severity(
        issue="General query",
        sub_issue="Information request",
        narrative="Where can I view monthly statement?",
        company_response="Closed with monetary relief",
    )
    assert sev == "Medium"

    # A High severity complaint elevated to Critical if closed with monetary relief
    sev_high = determine_severity(
        issue="Account frozen",
        sub_issue="",
        narrative="Cannot access funds.",
        company_response="Closed with monetary relief",
    )
    assert sev_high == "Critical"
