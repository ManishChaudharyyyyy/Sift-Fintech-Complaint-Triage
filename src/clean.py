import re

# Regex for matching URLs
URL_PATTERN = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)

# Regex for redaction tokens common in CFPB narratives (e.g., XXXX, XX/XX/XXXX)
REDACTION_PATTERN = re.compile(r"\b[xX]{2,}\b|[xX/]{4,}")

# Regex to collapse multiple whitespace characters
WHITESPACE_PATTERN = re.compile(r"\s+")

# Characters to keep: alphanumeric, standard punctuation relevant to complaints, Indian Rupee symbols
CLEAN_CHARS_PATTERN = re.compile(r"[^a-z0-9\s₹\.,\-\$]")


def clean_text(text: str) -> str:
    """Clean complaint text according to spec:
    - Lowercase
    - Remove URLs and XXXX redaction tokens
    - Keep digits and rupee/Rs/currency mentions (amounts matter)
    - Collapse extra whitespace
    - Do not stem
    """
    if not isinstance(text, str):
        return ""

    text = text.lower()
    text = URL_PATTERN.sub(" ", text)
    text = REDACTION_PATTERN.sub(" ", text)
    text = CLEAN_CHARS_PATTERN.sub(" ", text)
    text = WHITESPACE_PATTERN.sub(" ", text)
    return text.strip()
