from pathlib import Path
import os

# Resolve data and output paths relative to the classifier project.
os.chdir(Path(__file__).resolve().parents[1])

import pandas as pd

# Existing dataset splits
existing_files = {
    "train": "datasets/original/five_category_train_split.csv",
    "validation": "datasets/original/five_category_validation.csv",
    "test": "datasets/original/five_category_test.csv"
}

# Create output directory
output_dir = Path("datasets/combined_dataset")
output_dir.mkdir(parents=True, exist_ok=True)

# Store combined datasets
combined_splits = {}

# Process each dataset split separately
for split, filename in existing_files.items():

    # Load existing dataset
    existing = pd.read_csv(filename)

    # Keep only PropertyPilot records
    propertypilot = existing[
        existing["source_dataset"] == "PropertyPilot"
    ].copy()

    # Add prefix to existing similarity groups
    propertypilot["similarity_group"] = (
        "PropertyPilot/" +
        propertypilot["similarity_group"].astype(str)
    )

    # Load new IT dataset
    it = pd.read_csv(
        f"datasets/it_ticket_triage/cleaned/it_{split}.csv"
    )

    # Combine both datasets
    combined = pd.concat(
        [propertypilot, it],
        ignore_index=True
    )

    # Shuffle records
    combined = combined.sample(
        frac=1,
        random_state=42
    ).reset_index(drop=True)

    combined_splits[split] = combined

    # Display results
    print(f"\n===== {split.upper()} =====")
    print("PropertyPilot records:", len(propertypilot))
    print("IT Ticket Triage records:", len(it))
    print("Combined records:", len(combined))

# Verify similarity group and text separation
for first, second in [
    ("train", "validation"),
    ("train", "test"),
    ("validation", "test")
]:

    first_groups = set(
        combined_splits[first]["similarity_group"]
    )

    second_groups = set(
        combined_splits[second]["similarity_group"]
    )

    assert not first_groups & second_groups, (
        f"Similarity group overlap: {first} / {second}"
    )

    first_texts = set(
        combined_splits[first]["text"]
        .str.lower()
        .str.replace(r"\s+", " ", regex=True)
        .str.strip()
    )

    second_texts = set(
        combined_splits[second]["text"]
        .str.lower()
        .str.replace(r"\s+", " ", regex=True)
        .str.strip()
    )

    assert not first_texts & second_texts, (
        f"Text overlap: {first} / {second}"
    )

# Save combined datasets
for split, df in combined_splits.items():
    df.to_csv(
        output_dir / f"five_category_{split}.csv",
        index=False
    )

# Display final category distribution
distribution = pd.DataFrame({
    "Training": combined_splits["train"][
        "target_category"
    ].value_counts(),

    "Validation": combined_splits["validation"][
        "target_category"
    ].value_counts(),

    "Testing": combined_splits["test"][
        "target_category"
    ].value_counts()
})

distribution["Total"] = distribution.sum(axis=1)

print("\n===== FINAL RESULTS =====")
print("\nCategory distribution:")
print(distribution)

print("\nTotal records:", distribution["Total"].sum())

print("\nSource distribution:")
all_records = pd.concat(
    combined_splits.values(),
    ignore_index=True
)
print(all_records["source_dataset"].value_counts())

print("\nSimilarity group and exact text overlap: none")
print("Combined datasets saved successfully.")