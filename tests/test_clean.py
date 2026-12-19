import pytest
from src.clean import clean_text


def test_clean_text_basic():
    raw = "My account was debited Rs. 5000 without permission!"
    cleaned = clean_text(raw)
    assert "rs. 5000" in cleaned
    assert "account was debited" in cleaned


def test_clean_text_removes_urls():
    raw = "Check http://phishing-scam.com/login and www.fakebank.in right now"
    cleaned = clean_text(raw)
    assert "http" not in cleaned
    assert "phishing" not in cleaned
    assert "www.fakebank.in" not in cleaned


def test_clean_text_removes_xxxx_redaction():
    raw = "I called on XX/XX/XXXX and spoke to rep XXXX about card XXXX1234"
    cleaned = clean_text(raw)
    assert "xxxx" not in cleaned
    assert "1234" in cleaned


def test_clean_text_preserves_rupee_symbol():
    raw = "Refund of ₹12,500 is still pending."
    cleaned = clean_text(raw)
    assert "₹" in cleaned
    assert "12,500" in cleaned


def test_clean_text_handles_empty_or_non_string():
    assert clean_text("") == ""
    assert clean_text(None) == ""
