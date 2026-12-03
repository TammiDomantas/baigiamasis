from pathlib import Path
import os

# Resolve data and output paths relative to the classifier project.
os.chdir(Path(__file__).resolve().parents[1])

import pandas as pd

# Load dataset splits
train = pd.read_parquet("datasets/it_ticket_triage/train.parquet")
validation = pd.read_parquet("datasets/it_ticket_triage/validation.parquet")
test = pd.read_parquet("datasets/it_ticket_triage/test.parquet")

# Combine datasets for inspection
df = pd.concat([train, validation, test], ignore_index=True)

# Display dataset sizes
print("Training records:", len(train))
print("Validation records:", len(validation))
print("Testing records:", len(test))
print("Total records:", len(df))

# Display dataset columns
print("\nColumns:")
print(df.columns.tolist())

# Display example records
print("\nExample records:")
print(df.head(5).to_string(index=False))

# Display category distribution
if "category" in df.columns:
    print("\nCategory distribution:")
    print(df["category"].value_counts())

# Check missing values
print("\nMissing values:")
print(df.isna().sum())

# Check template identifiers
if "template_id" in df.columns:
    print("\nUnique templates:", df["template_id"].nunique())

# Check duplicate records
print("\nDuplicate records:", df.duplicated().sum())

# Check template overlap between dataset splits
train_templates = set(train["template_id"])
validation_templates = set(validation["template_id"])
test_templates = set(test["template_id"])

print("\nTemplate overlap:")
print("Training / Validation:",
      len(train_templates & validation_templates))

print("Training / Testing:",
      len(train_templates & test_templates))

print("Validation / Testing:",
      len(validation_templates & test_templates))

# Select relevant IT categories
selected_categories = [
    "Software",
    "Hardware",
    "Network",
    "Email",
    "Printer"
]

selected = df[df["category"].isin(selected_categories)].copy()

# Combine subject and body
selected["text"] = (
    selected["subject"] + ". " + selected["body"]
)

print("\nSelected records:", len(selected))
print("Selected templates:", selected["template_id"].nunique())

# Check duplicate ticket text
print("Duplicate ticket texts:",
      selected["text"].duplicated().sum())

# Display examples from each selected category
for category in selected_categories:
    print(f"\n===== {category} =====")

    examples = selected[selected["category"] == category]

    print(
        examples.sample(5, random_state=42)[
            ["subject", "body"]
        ].to_string(index=False)
    )