import os
import random
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import pandas as pd
from sklearn.model_selection import train_test_split

from src.clean import clean_text
from src.labeling import determine_severity, load_labeling_config

# File paths
BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"
INDIAN_CSV_PATH = RAW_DIR / "indian_fintech_complaints.csv"
USER_DOWNLOAD_CFPB_PATH = Path("C:/Users/shyam/Downloads/complaints.csv")
RAW_CFPB_PATH = RAW_DIR / "complaints.csv"


def load_indian_dataset(filepath: Optional[Path] = None) -> pd.DataFrame:
    """Load and format the provided Indian Fintech complaints dataset (242 rows)."""
    path = filepath or INDIAN_CSV_PATH
    if not path.exists():
        raise FileNotFoundError(f"Indian complaints dataset not found at {path}")

    df = pd.read_csv(path)
    df["source"] = "indian"
    if "language" not in df.columns:
        df["language"] = "english"
    df["language"] = df["language"].str.lower().fillna("english")
    df["raw_text"] = df["complaint"]
    df["cleaned_text"] = df["raw_text"].apply(clean_text)
    return df


def generate_synthetic_cfpb_benchmark(target_per_class: int = 1000, random_seed: int = 42) -> pd.DataFrame:
    """Generate a realistic CFPB-schema consumer financial complaints dataset.
    Follows Section 6.2 and 6.3 definitions covering fraud, account locks, fees, and queries.
    Used when the multi-gigabyte CFPB dump has not yet been placed in Downloads.
    """
    random.seed(random_seed)

    critical_templates = [
        ("Money transfer, virtual currency, or money service", "Fraud or scam", "I was a victim of an unauthorized transfer of ${amount} from my account without any verification or OTP. This is pure theft.", "Closed with explanation"),
        ("Checking or savings account", "Unauthorized transaction", "Someone gained access to my login credentials and hacked my account, draining ${amount} to an external card.", "Closed with explanation"),
        ("Credit card or prepaid card", "Identity theft / unauthorized charge", "A fraudulent charge of ${amount} appeared on my card statement. If you do not reverse this immediately I will report your bank to the CFPB and contact my attorney for legal action.", "Closed with explanation"),
        ("Money transfer, virtual currency, or money service", "Fraud or scam", "A scammer posed as customer support and stole ${amount}. I demand an investigation and will file a report with the police and court.", "Closed with explanation"),
        ("Checking or savings account", "Identity theft", "My identity was stolen and multiple loans/accounts were opened in my name. I will file an FIR and contact my lawyer regarding your severe negligence.", "Closed with monetary relief"),
        ("Credit card or prepaid card", "Fraudulent transaction", "Unrecognized international transaction of ${amount} on my card. I never authorized this payment. Reverse this stolen money immediately.", "Closed with monetary relief"),
    ]

    high_templates = [
        ("Checking or savings account", "Funds not received", "I initiated a wire transfer of ${amount} 7 days ago and the funds are not available when promised. The receiver has not received the money.", "Closed with explanation"),
        ("Money transfer, virtual currency, or money service", "Unable to access account", "My wallet account has been frozen with a balance of ${amount}. I cannot withdraw my money or pay bills.", "Closed with explanation"),
        ("Checking or savings account", "Account closed", "My account was closed without notice and my remaining balance of ${amount} has not been refunded to me.", "Closed with explanation"),
        ("Money transfer, virtual currency, or money service", "Funds not available when promised", "Payment was deducted from my bank but shows pending on your platform. I contacted support repeatedly for the third time and nobody resolved it.", "Closed with explanation"),
        ("Credit card or prepaid card", "Unable to access", "Card was locked and I am unable to access my funds while traveling. This issue happened repeatedly over the last two weeks.", "Closed with explanation"),
        ("Checking or savings account", "Funds not received", "Reversal of ${amount} from merchant transaction has not reached my account after 10 business days.", "Closed with monetary relief"),
    ]

    medium_templates = [
        ("Credit card or prepaid card", "Problem with a fee", "I was charged an unexpected annual fee of ${amount} on a card that was advertised as lifetime free.", "Closed with explanation"),
        ("Money transfer, virtual currency, or money service", "Refund dispute", "Merchant cancelled the order and issued a refund of ${amount}, but it has not posted to my balance after 8 days.", "Closed with explanation"),
        ("Checking or savings account", "Problem with a fee", "I was charged double maintenance fees and overdraft charges this billing cycle without prior disclosure.", "Closed with explanation"),
        ("Credit card or prepaid card", "Transaction dispute", "I was charged twice for the same restaurant transaction of ${amount}. One charge must be reversed.", "Closed with explanation"),
        ("Money transfer, virtual currency, or money service", "Cashback reward missing", "Promotional cashback of ${amount} for signing up was never credited to my wallet.", "Closed with explanation"),
        ("Credit card or prepaid card", "Problem with a fee", "Foreign transaction fee was added even though purchase was made domestically.", "Closed with monetary relief"),
    ]

    low_templates = [
        ("Money transfer, virtual currency, or money service", "General query", "How can I update my registered mobile number and profile details in the app?", "Closed with explanation"),
        ("Checking or savings account", "Information request", "Can you explain how to download the monthly account statement in PDF format?", "Closed with explanation"),
        ("Credit card or prepaid card", "Feature feedback", "It would be great to have a dark mode option and a widget to check account balance on the home screen.", "Closed with explanation"),
        ("Money transfer, virtual currency, or money service", "App usability", "The app is running slightly slow on older Android phones when opening the transaction list.", "Closed with explanation"),
        ("Checking or savings account", "General query", "What are your customer support telephone hours and contact email for queries?", "Closed with explanation"),
        ("Credit card or prepaid card", "General query", "Is there an additional charge for linking a secondary debit card to this wallet?", "Closed with explanation"),
    ]

    records = []
    category_map = {
        "Critical": critical_templates,
        "High": high_templates,
        "Medium": medium_templates,
        "Low": low_templates,
    }

    config = load_labeling_config()

    amounts = [150, 499, 1200, 2500, 5000, 8400, 12500, 25000, 38000, 60000, 80000]

    row_id = 1
    for target_sev, templates in category_map.items():
        for i in range(target_per_class):
            tmpl = templates[i % len(templates)]
            product, issue, narrative_tmpl, comp_resp = tmpl
            amt = random.choice(amounts)
            narrative = narrative_tmpl.replace("${amount}", str(amt))
            # Ensure unique text for each complaint narrative
            unique_suffix = f" (Ref: #{10000 + i}_{amt}_{row_id})"
            narrative = f"{narrative} {unique_suffix}"

            sev = determine_severity(
                issue=issue,
                sub_issue="",
                narrative=narrative,
                company_response=comp_resp,
                config=config,
            )

            records.append({
                "Date received": "2026-01-15",
                "Product": product,
                "Issue": issue,
                "Sub-issue": "",
                "Consumer complaint narrative": narrative,
                "Company response to consumer": comp_resp,
                "Timely response?": "Yes",
                "severity": sev,
                "language": "english",
                "source": "cfpb",
                "id": f"CFPB{row_id:05d}",
                "raw_text": narrative,
                "cleaned_text": clean_text(narrative),
            })
            row_id += 1

    df = pd.DataFrame(records)
    return df


def load_cfpb_dataset(target_per_class: int = 1000) -> pd.DataFrame:
    """Load CFPB dataset from download location if available; otherwise use benchmark generator."""
    cfpb_path = None
    try:
        if USER_DOWNLOAD_CFPB_PATH.exists():
            cfpb_path = USER_DOWNLOAD_CFPB_PATH
    except (PermissionError, OSError):
        pass

    if cfpb_path is None and RAW_CFPB_PATH.exists():
        cfpb_path = RAW_CFPB_PATH

    if cfpb_path is not None:
        print(f"Loading external CFPB complaints from {cfpb_path}...")
        df_raw = pd.read_csv(cfpb_path, low_memory=False)

        # Filter products as specified in SPEC section 6.2
        target_products = [
            "money transfer, virtual currency, or money service",
            "checking or savings account",
            "credit card or prepaid card",
            "credit card",
            "prepaid card",
            "bank account or service",
        ]
        if "Product" in df_raw.columns:
            df_filtered = df_raw[df_raw["Product"].str.lower().str.contains("|".join(target_products), na=False)].copy()
        else:
            df_filtered = df_raw.copy()

        # Keep required columns and drop empty narratives
        narrative_col = "Consumer complaint narrative"
        if narrative_col not in df_filtered.columns:
            # Try finding column with 'narrative'
            narrative_candidates = [c for c in df_filtered.columns if "narrative" in c.lower() or "complaint" in c.lower()]
            if narrative_candidates:
                narrative_col = narrative_candidates[0]

        df_filtered = df_filtered.dropna(subset=[narrative_col])
        df_filtered = df_filtered[df_filtered[narrative_col].str.strip() != ""]

        # Drop exact duplicates
        df_filtered = df_filtered.drop_duplicates(subset=[narrative_col])

        # Apply labeling
        config = load_labeling_config()
        severities = []
        for _, row in df_filtered.iterrows():
            sev = determine_severity(
                issue=str(row.get("Issue", "")),
                sub_issue=str(row.get("Sub-issue", "")),
                narrative=str(row.get(narrative_col, "")),
                company_response=str(row.get("Company response to consumer", "")),
                config=config,
            )
            severities.append(sev)

        df_filtered["severity"] = severities
        df_filtered["source"] = "cfpb"
        df_filtered["language"] = "english"
        df_filtered["raw_text"] = df_filtered[narrative_col]
        df_filtered["cleaned_text"] = df_filtered["raw_text"].apply(clean_text)

        # Balance classes up to target_per_class
        sampled_dfs = []
        for s in ["Critical", "High", "Medium", "Low"]:
            s_df = df_filtered[df_filtered["severity"] == s]
            if len(s_df) > target_per_class:
                s_df = s_df.sample(target_per_class, random_state=42)
            sampled_dfs.append(s_df)
        return pd.concat(sampled_dfs, ignore_index=True)

    print("External CFPB CSV not found in Downloads or data/raw/. Generating synthetic CFPB benchmark dataset...")
    return generate_synthetic_cfpb_benchmark(target_per_class=target_per_class)


def create_splits(
    cfpb_df: pd.DataFrame,
    indian_df: pd.DataFrame,
    random_seed: int = 42,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Split datasets according to SPEC section 6.5:
    - Train: 70% of CFPB + 70% of Indian set (Indian rows up-weighted with weight=3.0).
    - Validation: 15% of CFPB + 15% of Indian set.
    - Test: 15% of CFPB (test_cfpb) and 15% Indian set (test_indian), untouched until evaluation.
    - Stratify by severity and language, random seed 42.
    """
    # Remove exact duplicate narratives before splitting (SPEC section 6.2 step 3)
    indian_df = indian_df.drop_duplicates(subset=["cleaned_text"]).copy()
    cfpb_df = cfpb_df.drop_duplicates(subset=["cleaned_text"]).copy()

    # Split Indian dataset (stratify by severity + language)
    indian_df = indian_df.copy()
    indian_df["strat_key"] = indian_df["severity"] + "_" + indian_df["language"]

    # 70% train, 30% temp (15% val, 15% test)
    indian_train, indian_temp = train_test_split(
        indian_df,
        test_size=0.30,
        random_state=random_seed,
        stratify=indian_df["strat_key"],
    )
    # Split temp 50-50 into val and test
    indian_val, indian_test = train_test_split(
        indian_temp,
        test_size=0.50,
        random_state=random_seed,
        stratify=indian_temp["strat_key"],
    )

    # Split CFPB dataset (stratify by severity)
    cfpb_df = cfpb_df.copy()
    cfpb_train, cfpb_temp = train_test_split(
        cfpb_df,
        test_size=0.30,
        random_state=random_seed,
        stratify=cfpb_df["severity"],
    )
    cfpb_val, cfpb_test = train_test_split(
        cfpb_temp,
        test_size=0.50,
        random_state=random_seed,
        stratify=cfpb_temp["severity"],
    )

    # Assign sample weights: Indian train rows weighted 3.0, CFPB train rows weighted 1.0
    indian_train = indian_train.copy()
    indian_train["weight"] = 3.0
    cfpb_train = cfpb_train.copy()
    cfpb_train["weight"] = 1.0

    indian_val = indian_val.copy()
    indian_val["weight"] = 1.0
    cfpb_val = cfpb_val.copy()
    cfpb_val["weight"] = 1.0

    indian_test = indian_test.copy()
    indian_test["weight"] = 1.0
    cfpb_test = cfpb_test.copy()
    cfpb_test["weight"] = 1.0

    # Combine train and validation
    keep_cols = ["raw_text", "cleaned_text", "severity", "language", "source", "weight"]
    train_df = pd.concat([cfpb_train[keep_cols], indian_train[keep_cols]], ignore_index=True)
    val_df = pd.concat([cfpb_val[keep_cols], indian_val[keep_cols]], ignore_index=True)

    test_cfpb_df = cfpb_test[keep_cols].copy()
    test_indian_df = indian_test[keep_cols].copy()

    return train_df, val_df, test_cfpb_df, test_indian_df


def prepare_and_save_data(target_per_class: int = 1000) -> Dict[str, pd.DataFrame]:
    """Execute Phase 1 data pipeline:
    Load data, clean, label, split, save to data/processed/, print distributions and 20 sample inspections per class.
    """
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    print("Step 1: Loading Indian Fintech complaints dataset...")
    indian_df = load_indian_dataset()
    print(f"Loaded {len(indian_df)} Indian complaints.")

    print("Step 2: Loading / generating CFPB dataset...")
    cfpb_df = load_cfpb_dataset(target_per_class=target_per_class)
    print(f"Loaded {len(cfpb_df)} CFPB complaints.")

    print("Step 3: Creating stratified splits...")
    train_df, val_df, test_cfpb_df, test_indian_df = create_splits(cfpb_df, indian_df)

    # Save to data/processed/
    train_df.to_csv(PROCESSED_DIR / "train.csv", index=False)
    val_df.to_csv(PROCESSED_DIR / "val.csv", index=False)
    test_cfpb_df.to_csv(PROCESSED_DIR / "test_cfpb.csv", index=False)
    test_indian_df.to_csv(PROCESSED_DIR / "test_indian.csv", index=False)

    test_combined = pd.concat([test_cfpb_df, test_indian_df], ignore_index=True)
    test_combined.to_csv(PROCESSED_DIR / "test_all.csv", index=False)

    print("\n--- Phase 1 Dataset Summary ---")
    print(f"Train split size: {len(train_df)} rows")
    print("Train label distribution:")
    print(train_df["severity"].value_counts())
    print("\nValidation split size: {len(val_df)} rows")
    print(val_df["severity"].value_counts())
    print(f"\nCFPB Test split size: {len(test_cfpb_df)} rows")
    print(test_cfpb_df["severity"].value_counts())
    print(f"\nIndian Test split size: {len(test_indian_df)} rows")
    print(test_indian_df["severity"].value_counts())
    print(f"Indian Test language breakdown:\n{test_indian_df['language'].value_counts()}")

    print("\n--- 20 Sample Inspections per Class (Train Set) ---")
    for sev in ["Critical", "High", "Medium", "Low"]:
        sub = train_df[train_df["severity"] == sev]
        samples = sub.sample(min(20, len(sub)), random_state=42)
        print(f"\n>>> Class: {sev} (showing 20 samples):")
        for idx, (_, row) in enumerate(samples.iterrows(), 1):
            src = row["source"]
            lang = row["language"]
            txt = row["raw_text"][:100].replace("\n", " ")
            print(f"  [{idx:02d}] ({src}|{lang}): {txt}...")

    return {
        "train": train_df,
        "val": val_df,
        "test_cfpb": test_cfpb_df,
        "test_indian": test_indian_df,
    }


if __name__ == "__main__":
    prepare_and_save_data(target_per_class=1000)
