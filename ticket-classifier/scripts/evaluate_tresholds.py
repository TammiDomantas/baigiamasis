from pathlib import Path
import os

# Resolve data and output paths relative to the classifier project.
os.chdir(Path(__file__).resolve().parents[1])

import pandas as pd
import numpy as np
import json

# Load validation decision scores
df = pd.read_csv("results/validation_decision_scores.csv")

# Identify supported and unsupported requests
known = df["expected_category"] != "unknown"
unknown = ~known

# Identify correct predictions
correct = (
    known &
    (df["expected_category"] == df["predicted_category"])
)

# Store threshold evaluation results
results = []

# Evaluate different reliability thresholds
for threshold in np.arange(0, 1.2, 0.1):

    threshold = round(float(threshold), 1)

    # Determine accepted and rejected predictions
    accepted = df["decision_score"] >= threshold
    rejected = ~accepted

    # Count classification results
    correct_accepted = int((accepted & correct).sum())

    incorrect_accepted = int(
        (accepted & known & ~correct).sum()
    )

    unknown_accepted = int(
        (accepted & unknown).sum()
    )

    total_accepted = int(accepted.sum())
    manual_review = int(rejected.sum())

    # Calculate evaluation metrics
    accepted_accuracy = (
        correct_accepted / total_accepted
        if total_accepted > 0 else 0
    )

    coverage = total_accepted / len(df)

    unknown_rejection_rate = (
        (rejected & unknown).sum() / unknown.sum()
    )

    results.append({
        "threshold": threshold,
        "correct_accepted": correct_accepted,
        "incorrect_accepted": incorrect_accepted,
        "unknown_accepted": unknown_accepted,
        "manual_review": manual_review,
        "accepted_accuracy": accepted_accuracy,
        "coverage": coverage,
        "unknown_rejection_rate": unknown_rejection_rate
    })

# Convert results to a DataFrame
results_df = pd.DataFrame(results)

# Display threshold comparison
print("\n===== THRESHOLD EVALUATION =====")
print(results_df.round(4).to_string(index=False))

# Save evaluation results
results_df.to_csv(
    "results/threshold_evaluation.csv",
    index=False
)

# Select thresholds meeting reliability requirements
eligible = results_df[
    (results_df["unknown_accepted"] == 0) &
    (results_df["accepted_accuracy"] >= 0.91)
]

if eligible.empty:
    raise ValueError("No suitable threshold found")

# Maximize correctly accepted predictions
# Prefer higher accuracy if results are tied
selected = eligible.sort_values(
    ["correct_accepted", "accepted_accuracy"],
    ascending=False
).iloc[0]

threshold = float(selected["threshold"])

print("\n===== SELECTED THRESHOLD =====")
print(selected.to_string())

# Save reliability configuration
config = {
    "model": "ticket_classifier_v2.joblib",
    "score_method": "max_decision_function",
    "threshold": threshold
}

with open("models/classifier_config.json", "w") as file:
    json.dump(config, file, indent=4)

print("\nSaved as threshold_evaluation.csv")
print("Saved as classifier_config.json")