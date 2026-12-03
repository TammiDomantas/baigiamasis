from pathlib import Path
import os

# Resolve data and output paths relative to the classifier project.
os.chdir(Path(__file__).resolve().parents[1])

import pandas as pd
import joblib
import numpy as np
import json

from sklearn.metrics import (
    accuracy_score,
    f1_score,
    classification_report,
    ConfusionMatrixDisplay
)

import matplotlib.pyplot as plt

# Load reliability configuration
with open("models/classifier_config.json", "r") as file:
    config = json.load(file)

threshold = config["threshold"]

# Load trained classification model
model = joblib.load(Path("models") / config["model"])

print("Model:", config["model"])
print("Reliability threshold:", threshold)

# Define testing datasets
datasets = {
    "Dataset test": "datasets/combined_dataset/five_category_test.csv",
    "Additional test": "datasets/manual_test.csv"
}

# Evaluate both testing datasets
for name, filename in datasets.items():

    print(f"\n===== {name.upper()} =====")

    # Load testing dataset
    test = pd.read_csv(filename)

    X = test["text"].fillna("")
    y = test["target_category"]

    # Predict categories
    predictions = model.predict(X)

    # Get highest SVM decision score
    scores = np.max(
        model.decision_function(X),
        axis=1
    )

    # Identify supported and unsupported requests
    known = y != "unknown"
    unknown = ~known

    # Evaluate classification without threshold
    print("\n--- WITHOUT THRESHOLD ---")

    accuracy = accuracy_score(
        y[known],
        predictions[known]
    )

    macro_f1 = f1_score(
        y[known],
        predictions[known],
        average="macro"
    )

    print("Total requests:", len(test))
    print("Supported requests:", known.sum())
    print("Unsupported requests:", unknown.sum())

    print(f"Accuracy: {accuracy:.4f}")
    print(f"Macro F1: {macro_f1:.4f}")

    print("\nClassification report:")
    print(classification_report(
        y[known],
        predictions[known],
        zero_division=0
    ))

    # Save confusion matrix as an image
    ConfusionMatrixDisplay.from_predictions(
        y[known],
        predictions[known],
        xticks_rotation=90,
        cmap="Blues"
    )

    plt.title(f"{name} - Confusion Matrix")
    plt.tight_layout()

    plt.savefig(
        "results/" + name.lower().replace(" ", "_")
        + "_confusion_matrix.png",
        dpi=150,
        bbox_inches="tight"
    )

    plt.close()

    # Apply reliability threshold
    accepted = scores >= threshold
    rejected = ~accepted

    # Identify correct predictions
    correct = known & (y == predictions)

    # Count classification results
    correct_accepted = int(
        (accepted & correct).sum()
    )

    incorrect_accepted = int(
        (accepted & known & ~correct).sum()
    )

    unknown_accepted = int(
        (accepted & unknown).sum()
    )

    known_rejected = int(
        (rejected & known).sum()
    )

    unknown_rejected = int(
        (rejected & unknown).sum()
    )

    total_accepted = int(accepted.sum())
    manual_review = int(rejected.sum())

    # Calculate reliability metrics
    accepted_accuracy = (
        correct_accepted / total_accepted
        if total_accepted > 0 else 0
    )

    coverage = total_accepted / len(test)

    known_coverage = (
        (accepted & known).sum() / known.sum()
    )

    # Display classification results with threshold
    print("\n--- WITH THRESHOLD ---")

    print("Correct accepted:", correct_accepted)
    print("Incorrect accepted:", incorrect_accepted)
    print("Unknown accepted:", unknown_accepted)
    print("Known rejected:", known_rejected)
    print("Unknown rejected:", unknown_rejected)
    print("Total accepted:", total_accepted)
    print("Manual review:", manual_review)

    print(f"\nAccepted accuracy: {accepted_accuracy:.4f}")
    print(f"Overall coverage: {coverage:.4f}")
    print(f"Supported request coverage: {known_coverage:.4f}")

    # Calculate unsupported request rejection rate
    if unknown.sum() > 0:

        unknown_rejection_rate = (
            unknown_rejected / unknown.sum()
        )

        print(
            "Unknown rejection rate:",
            f"{unknown_rejection_rate:.4f}"
        )

    # Store individual classification results
    results = pd.DataFrame({
        "text": X,
        "expected_category": y,
        "predicted_category": predictions,
        "decision_score": scores,
        "correct": correct,
        "accepted": accepted
    })

    # Determine final classification outcome
    results["classification_status"] = np.where(
        accepted,
        "completed",
        "manual_review"
    )

    results["final_category"] = np.where(
        accepted,
        predictions,
        ""
    )

    # Save testing results
    output_file = (
        "results/" + name.lower().replace(" ", "_")
        + "_results.csv"
    )

    results.to_csv(output_file, index=False)

    print(f"\nSaved as {output_file}")

print("\n===== EVALUATION COMPLETE =====")