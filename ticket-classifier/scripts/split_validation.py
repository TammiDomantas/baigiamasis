from pathlib import Path
import os

# Resolve data and output paths relative to the classifier project.
os.chdir(Path(__file__).resolve().parents[1])

import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

# Load datasets
train = pd.read_csv("datasets/original/five_category_train.csv")
test = pd.read_csv("datasets/original/five_category_test.csv")

# Split into training and validation
splitter = StratifiedGroupKFold(
    n_splits=5,
    shuffle=True,
    random_state=42
)

train_indices, validation_indices = next(
    splitter.split(
        train["text"],
        train["target_category"],
        groups=train["similarity_group"]
    )
)

# Create separate datasets
new_train = train.iloc[train_indices].copy()
validation = train.iloc[validation_indices].copy()

# Check that similarity groups do not overlap
train_groups = set(new_train["similarity_group"])
validation_groups = set(validation["similarity_group"])
test_groups = set(test["similarity_group"])

assert not train_groups.intersection(validation_groups)
assert not train_groups.intersection(test_groups)
assert not validation_groups.intersection(test_groups)

# Save new datasets
new_train.to_csv(
    "datasets/original/five_category_train_split.csv",
    index=False
)

validation.to_csv(
    "datasets/original/five_category_validation.csv",
    index=False
)

# Display dataset sizes
print("Training records:", len(new_train))
print("Validation records:", len(validation))
print("Testing records:", len(test))

# Display category distribution
distribution = pd.DataFrame({
    "Training": new_train["target_category"].value_counts(),
    "Validation": validation["target_category"].value_counts(),
    "Testing": test["target_category"].value_counts()
})

print("\nCategory distribution:")
print(distribution)

print("\nSimilarity group overlap: none")
print("\nDatasets saved successfully.")