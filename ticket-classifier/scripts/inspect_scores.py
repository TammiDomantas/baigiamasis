from pathlib import Path
import os

# Resolve data and output paths relative to the classifier project.
os.chdir(Path(__file__).resolve().parents[1])

import pandas as pd
import joblib
import numpy as np

# Load trained classification model
model = joblib.load("models/ticket_classifier_v2.joblib")

# Load additional validation dataset
validation = pd.read_csv("datasets/manual_validation.csv")

X = validation["text"].fillna("")
y = validation["target_category"]

# Predict categories
predictions = model.predict(X)

# Get SVM decision scores
decision_scores = model.decision_function(X)

# Get highest decision score for each prediction
scores = np.max(decision_scores, axis=1)

# Store classification results
results = pd.DataFrame({
    "text": X,
    "expected_category": y,
    "predicted_category": predictions,
    "decision_score": scores
})

# Determine whether prediction is correct
results["correct"] = (
    results["expected_category"] ==
    results["predicted_category"]
)

# Separate known and unknown requests
known = results[
    results["expected_category"] != "unknown"
]

unknown = results[
    results["expected_category"] == "unknown"
]

correct = known[known["correct"]]
incorrect = known[~known["correct"]]

# Display classification results
print("Total requests:", len(results))
print("Known requests:", len(known))
print("Unknown requests:", len(unknown))

print("\nCorrect known predictions:", len(correct))
print("Incorrect known predictions:", len(incorrect))

# Display decision score statistics
print("\n===== CORRECT PREDICTIONS =====")
print(correct["decision_score"].describe())

print("\n===== INCORRECT PREDICTIONS =====")
print(incorrect["decision_score"].describe())

print("\n===== UNKNOWN REQUESTS =====")
print(unknown["decision_score"].describe())

# Save results for further analysis
results.to_csv(
    "results/validation_decision_scores.csv",
    index=False
)

print("\nSaved as validation_decision_scores.csv")