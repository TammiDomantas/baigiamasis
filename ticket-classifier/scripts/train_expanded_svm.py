from pathlib import Path
import hashlib
import json
from time import perf_counter
import joblib
import numpy as np
import pandas as pd
import sklearn

from sklearn.base import clone
from sklearn.metrics import accuracy_score, f1_score

ROOT = Path(__file__).resolve().parents[1]

TRAIN = ROOT / "datasets/combined_dataset/five_category_train_expanded.csv"
VALIDATION = ROOT / "datasets/combined_dataset/five_category_validation.csv"
MANUAL_VALIDATION = ROOT / "datasets/manual_validation.csv"

BASELINE = ROOT / "models/ticket_classifier_v2.joblib"

MODEL_DIR = ROOT / "models/expanded_svm"
RESULTS_DIR = ROOT / "results/expanded_svm"

MODEL_DIR.mkdir(parents=True, exist_ok=True)
RESULTS_DIR.mkdir(parents=True, exist_ok=True)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


# Load datasets.
train = pd.read_csv(TRAIN)
validation = pd.read_csv(VALIDATION)
manual = pd.read_csv(MANUAL_VALIDATION)

print(f"Training records: {len(train)}")
print(f"Validation records: {len(validation)}")
print(f"Manual validation records: {len(manual)}")

# clone the baseline
baseline = joblib.load(BASELINE)

if type(baseline.named_steps["classifier"]).__name__ != "LinearSVC":
    raise ValueError("Expected the original LinearSVC pipeline.")

model = clone(baseline)

# train with expanded data.
start = perf_counter()

model.fit(
    train["text"].fillna(""),
    train["target_category"],
)

training_seconds = perf_counter() - start

# evaluate on the original validation split
predictions = model.predict(validation["text"].fillna(""))

accuracy = accuracy_score(
    validation["target_category"],
    predictions,
)

macro_f1 = f1_score(
    validation["target_category"],
    predictions,
    average="macro",
)

print(f"Original validation accuracy: {accuracy:.4f}")
print(f"Original validation macro F1: {macro_f1:.4f}")
print(f"Training time: {training_seconds:.2f}s")

# predict on the manual threshold validation dataset
X = manual["text"].fillna("")
y = manual["target_category"].to_numpy()

predictions = model.predict(X)
scores = np.max(model.decision_function(X), axis=1)

known = y != "unknown"
unknown = ~known
correct = known & (predictions == y)

if not known.any() or not unknown.any():
    raise ValueError("Validation requires known and unknown requests.")

validation_results = manual.assign(
    predicted_category=predictions,
    decision_score=scores,
)

validation_results.to_csv(
    RESULTS_DIR / "validation_predictions.csv",
    index=False,
    encoding="utf-8-sig",
)

# apply the original threshold 
results = []

for value in np.arange(0, 1.2, 0.1):
    threshold = round(float(value), 1)

    accepted = scores >= threshold

    correct_accepted = int((accepted & correct).sum())
    incorrect_accepted = int(
        (accepted & known & ~correct).sum()
    )
    unknown_accepted = int((accepted & unknown).sum())
    total_accepted = int(accepted.sum())

    results.append({
        "threshold": threshold,
        "correct_accepted": correct_accepted,
        "incorrect_accepted": incorrect_accepted,
        "unknown_accepted": unknown_accepted,
        "manual_review": int((~accepted).sum()),
        "accepted_accuracy": (
            correct_accepted / total_accepted
            if total_accepted else 0
        ),
        "coverage": total_accepted / len(manual),
        "unknown_rejection_rate": (
            int((~accepted & unknown).sum()) / unknown.sum()
        ),
    })

results_df = pd.DataFrame(results)

results_df.to_csv(
    RESULTS_DIR / "threshold_evaluation.csv",
    index=False,
)

print("\nThreshold evaluation:")
print(results_df.round(4).to_string(index=False))

# original reliability requirements.
eligible = results_df[
    (results_df["unknown_accepted"] == 0)
    & (results_df["accepted_accuracy"] >= 0.91)
]

if eligible.empty:
    raise ValueError(
        "No threshold meets the original reliability requirements."
    )

selected = eligible.sort_values(
    ["correct_accepted", "accepted_accuracy"],
    ascending=False,
).iloc[0]

threshold = float(selected["threshold"])

print("\nSelected threshold:")
print(selected.to_string())

# store model separately
model_path = MODEL_DIR / "ticket_classifier_svm_expanded.joblib"

joblib.dump(model, model_path)

config = {
    "model": model_path.name,
    "score_method": "max_decision_function",
    "threshold": threshold,
}

(MODEL_DIR / "classifier_config.json").write_text(
    json.dumps(config, indent=4),
    encoding="utf-8",
)

metadata = {
    "training_records": len(train),
    "training_dataset_sha256": sha256(TRAIN),
    "validation_dataset_sha256": sha256(VALIDATION),
    "manual_validation_dataset_sha256": sha256(MANUAL_VALIDATION),
    "baseline_model_sha256": sha256(BASELINE),
    "model_sha256": sha256(model_path),
    "scikit_learn_version": sklearn.__version__,
    "training_seconds": training_seconds,
    "original_validation_accuracy": accuracy,
    "original_validation_macro_f1": macro_f1,
    "threshold": threshold,
}

(RESULTS_DIR / "training_metrics.json").write_text(
    json.dumps(metadata, indent=4),
    encoding="utf-8",
)

print(f"\nModel saved to: {MODEL_DIR}")
print(f"Results saved to: {RESULTS_DIR}")