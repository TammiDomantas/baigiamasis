from pathlib import Path
import os

# Resolve data and output paths relative to the classifier project.
os.chdir(Path(__file__).resolve().parents[1])

import pandas as pd

# Load dataset splits
train = pd.read_parquet("datasets/it_ticket_triage/train.parquet")
validation = pd.read_parquet("datasets/it_ticket_triage/validation.parquet")
test = pd.read_parquet("datasets/it_ticket_triage/test.parquet")

# Combine datasets
df = pd.concat([train, validation, test], ignore_index=True)

# Select relevant IT categories
selected_categories = [
    "Software",
    "Hardware",
    "Network",
    "Email",
    "Printer"
]

selected = df[df["category"].isin(selected_categories)].copy()

# Select one representative record from each template
templates = selected.groupby("template_id").first().reset_index()

# Select relevant columns
templates = templates[
    ["template_id", "category", "subject", "body"]
]

# Sort templates by category and identifier
templates = templates.sort_values(
    ["category", "template_id"]
)

# Save templates for inspection
templates.to_csv(
    "results/it_templates_review.csv",
    index=False,
    encoding="utf-8-sig"
)

print("Templates to review:", len(templates))
print("Saved as it_templates_review.csv")