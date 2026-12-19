import pytest
from src.predict import predict_complaint


def test_predict_critical_by_rule():
    text = "Bina meri permission ke auto-debit mandate bana aur 12,000 rupaye kat gaye. Fraud investigation chahiye."
    res = predict_complaint(text)
    assert res["severity"] == "Critical"
    assert res["rule_fired"] is True
    assert len(res["reason"]) > 0
    assert "Critical" in res["reason"]


def test_predict_low_severity_reason():
    text = "What are your customer support hours and how do I download monthly statement?"
    res = predict_complaint(text)
    assert res["severity"] == "Low"
    assert len(res["reason"]) > 0
    assert res["sla_hours"] == 120


def test_predict_input_length_validation():
    long_text = "a" * 2001
    with pytest.raises(ValueError, match="exceeds maximum allowed length"):
        predict_complaint(long_text)


def test_predict_empty_text_validation():
    with pytest.raises(ValueError, match="non-empty string"):
        predict_complaint("   ")


def test_every_prediction_returns_reason():
    test_samples = [
        "Refund of 899 is still not credited after 12 days.",
        "Mera account hack ho gaya aur naye device se login hua.",
        "Can I link two bank accounts to the same wallet?",
        "Transaction declined on UPI but 9999 debited from my account.",
    ]
    for sample in test_samples:
        res = predict_complaint(sample)
        assert isinstance(res["reason"], str)
        assert len(res["reason"].strip()) > 10
        assert res["reason"].endswith(".")
