from pathlib import Path
import re
import unicodedata
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "datasets"
COMBINED = DATA / "combined_dataset"

TRAIN = COMBINED / "five_category_train.csv"
CANDIDATES = DATA / "fmucd_review_candidates.csv"

OUTPUT = COMBINED / "five_category_train_expanded.csv"
SUPPLEMENT = DATA / "fmucd_approved.csv"


def normalize(text):
    text = unicodedata.normalize("NFKC", str(text))
    return re.sub(r"\s+", " ", text).strip().casefold()


train = pd.read_csv(TRAIN, dtype=str).fillna("")
candidates = pd.read_csv(CANDIDATES, dtype=str).fillna("")

approved = candidates[
    candidates["review_decision"] == "approved"
].copy()

# Check overlap with existing datasets.
existing_files = [
    TRAIN,
    COMBINED / "five_category_validation.csv",
    COMBINED / "five_category_test.csv",
    DATA / "manual_validation.csv",
    DATA / "manual_test.csv",
    DATA / "diagnostic_v1.csv",
]

seen = set()

for path in existing_files:
    df = pd.read_csv(path)

    if "text" not in df.columns:
        raise ValueError(f"Missing text column: {path}")

    seen.update(
        normalize(text)
        for text in df["text"].dropna()
    )

valid_categories = set(train["target_category"])
new_records = []
excluded = 0

for _, row in approved.iterrows():
    text = row["reviewed_text"].strip()
    category = row["reviewed_category"].strip()
    key = normalize(text)

    if category not in valid_categories:
        raise ValueError(f"Invalid category: {category}")

    if not key or key in seen:
        excluded += 1
        continue

    seen.add(key)

    new_records.append({
        "text": text,
        "target_category": category,
        "source_dataset": "FMUCD_v1",
        "source_category": row["source_system"],
        "source_id": row["candidate_id"],
        "similarity_group": f"fmucd_{row['candidate_id']}",
    })

supplement = pd.DataFrame(
    new_records,
    columns=train.columns,
)

expanded = pd.concat(
    [train, supplement],
    ignore_index=True,
)

supplement.to_csv(SUPPLEMENT, index=False)
expanded.to_csv(OUTPUT, index=False)

print(f"Original training records: {len(train)}")
print(f"Approved candidates: {len(approved)}")
print(f"Excluded duplicates or empty texts: {excluded}")
print(f"Added records: {len(supplement)}")
print(f"Expanded training records: {len(expanded)}")

print("\nAdded records per category:")
print(supplement["target_category"].value_counts())

print("\nExpanded dataset distribution:")
print(expanded["target_category"].value_counts())

print(f"\nSaved: {OUTPUT}")
print(f"Saved: {SUPPLEMENT}")