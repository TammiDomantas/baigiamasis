from pathlib import Path
import os

# Resolve data and output paths relative to the classifier project.
os.chdir(Path(__file__).resolve().parents[1])

import pandas as pd

# Select relevant IT categories
selected_categories = [
    "Software",
    "Hardware",
    "Network",
    "Email",
    "Printer"
]

# Exclude templates unrelated to technical faults
excluded_templates = [
    "Email/3/0",
    "Email/3/2",
    "Email/5/1",
    "Email/6/1",
    "Hardware/6/0",
    "Hardware/6/1",
    "Hardware/6/2",
    "Network/6/0",
    "Printer/2/0",
    "Printer/5/1",
    "Software/1/0",
    "Software/1/1",
    "Software/1/2"
]

# Create output directory
output_dir = Path("datasets/it_ticket_triage/cleaned")
output_dir.mkdir(parents=True, exist_ok=True)

# Store cleaned datasets
cleaned_splits = {}

# Process each original dataset split separately
for split in ["train", "validation", "test"]:

    df = pd.read_parquet(
        f"datasets/it_ticket_triage/{split}.parquet"
    )

    original_count = len(df)

    # Keep relevant categories
    df = df[
        df["category"].isin(selected_categories)
    ].copy()

    selected_count = len(df)

    # Remove unsuitable templates
    df = df[
        ~df["template_id"].isin(excluded_templates)
    ].copy()

    # Combine subject and body
    df["text"] = (
        df["subject"] + ". " + df["body"]
    )

    # Normalize whitespace
    df["text"] = (
        df["text"]
        .str.replace(r"\s+", " ", regex=True)
        .str.strip()
    )

    # Remove duplicate ticket texts
    df = df.drop_duplicates(subset=["text"])

    # Map records to our system category
    df["target_category"] = "IT problemos"

    # Preserve original dataset information
    df["source_dataset"] = "IT Ticket Triage"
    df["source_category"] = df["category"]
    df["source_id"] = df["id"]

    # Use template identifiers as similarity groups
    df["similarity_group"] = (
        "IT_Triage/" + df["template_id"]
    )

    # Match existing combined dataset structure
    df = df[[
        "text",
        "target_category",
        "source_dataset",
        "source_category",
        "source_id",
        "similarity_group"
    ]]

    cleaned_splits[split] = df

    # Display filtering results
    print(f"\n===== {split.upper()} =====")
    print("Original records:", original_count)
    print("Selected records:", selected_count)
    print("Cleaned records:", len(df))

    print("\nCategory distribution:")
    print(df["source_category"].value_counts())

# Verify separation between all splits
for first, second in [
    ("train", "validation"),
    ("train", "test"),
    ("validation", "test")
]:
    first_groups = set(
        cleaned_splits[first]["similarity_group"]
    )

    second_groups = set(
        cleaned_splits[second]["similarity_group"]
    )

    assert not first_groups & second_groups, (
        f"Template overlap: {first} / {second}"
    )

    first_texts = set(
        cleaned_splits[first]["text"].str.lower()
    )

    second_texts = set(
        cleaned_splits[second]["text"].str.lower()
    )

    assert not first_texts & second_texts, (
        f"Text overlap: {first} / {second}"
    )

# Save cleaned datasets
for split, df in cleaned_splits.items():
    df.to_csv(
        output_dir / f"it_{split}.csv",
        index=False
    )

# Display final results
combined = pd.concat(
    cleaned_splits.values(),
    ignore_index=True
)

print("\n===== FINAL RESULTS =====")
print("Total cleaned records:", len(combined))
print("Unique templates:",
      combined["similarity_group"].nunique())

print("\nFinal category distribution:")
print(combined["source_category"].value_counts())

print("\nTemplate and exact text overlap: none")
print("Cleaned datasets saved successfully.")