import pytest
from src.rules import check_hard_rules


def test_rule_legal_regulatory_threat_rbi():
    fired, name, terms, cat = check_hard_rules("Agar 48 ghante mein paisa nahi aaya to main RBI Ombudsman me jaunga")
    assert fired is True
    assert name == "legal_regulatory_threat"
    assert "rbi" in terms or "ombudsman" in terms


def test_rule_legal_regulatory_threat_police():
    fired, name, terms, cat = check_hard_rules("I am going to file an FIR at the police station against your company.")
    assert fired is True
    assert name == "legal_regulatory_threat"
    assert "fir" in terms or "police" in terms


def test_rule_fraud_or_scam():
    fired, name, terms, cat = check_hard_rules("This was a fake support scam and 25000 was stolen.")
    assert fired is True
    assert name == "fraud_or_scam"
    assert "scam" in terms or "fake support" in terms


def test_rule_unauthorized_access():
    fired, name, terms, cat = check_hard_rules("Mera SIM swap hua aur kisi ne bina OTP ke paise nikal liye")
    assert fired is True
    assert name == "unauthorized_access_or_takeover"
    assert "sim swap" in terms or "bina otp" in terms


def test_no_rule_for_benign_complaint():
    fired, name, terms, cat = check_hard_rules("App splash screen is slightly slow on older phones.")
    assert fired is False
    assert name is None
    assert terms == []
