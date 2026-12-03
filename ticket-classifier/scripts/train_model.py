from pathlib import Path
import os

# Resolve data and output paths relative to the classifier project.
os.chdir(Path(__file__).resolve().parents[1])

import pandas as pd
import joblib

from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.svm import LinearSVC
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    classification_report,
    ConfusionMatrixDisplay
)

import matplotlib.pyplot as plt

# Load datasets
train = pd.read_csv("datasets/combined_dataset/five_category_train.csv")
validation = pd.read_csv("datasets/combined_dataset/five_category_validation.csv")

print("Training columns:", train.columns.tolist())
print("Validation columns:", validation.columns.tolist())

print("\nTraining records:", len(train))
print("Validation records:", len(validation))

TEXT_COLUMN = "text"
LABEL_COLUMN = "target_category"

X_train = train[TEXT_COLUMN].fillna("")
y_train = train[LABEL_COLUMN]

X_validation = validation[TEXT_COLUMN].fillna("")
y_validation = validation[LABEL_COLUMN]

# Define classification models
models = {
    "Logistic Regression": LogisticRegression(
        max_iter=1000,
        class_weight="balanced",
        random_state=42
    ),
    "Linear SVM": LinearSVC(
        class_weight="balanced",
        random_state=42
    )
}

results = {}

# Train and evaluate
for name, classifier in models.items():
    print(f"\n===== {name} =====")

    pipeline = Pipeline([
        ("tfidf", TfidfVectorizer(
            lowercase=True,
            ngram_range=(1, 2),
            max_features=20000
        )),
        ("classifier", classifier)
    ])

    pipeline.fit(X_train, y_train)

    # Evaluate using validation data
    predictions = pipeline.predict(X_validation)

    accuracy = accuracy_score(y_validation, predictions)
    macro_f1 = f1_score(
        y_validation,
        predictions,
        average="macro"
    )

    results[name] = {
        "accuracy": accuracy,
        "macro_f1": macro_f1,
        "model": pipeline
    }

    print(f"Validation accuracy: {accuracy:.4f}")
    print(f"Validation Macro F1: {macro_f1:.4f}")

    print("\nClassification report:")
    print(classification_report(
        y_validation,
        predictions,
        zero_division=0
    ))

    # Save confusion matrix as an image
    ConfusionMatrixDisplay.from_predictions(
        y_validation,
        predictions,
        xticks_rotation=90,
        cmap="Blues"
    )

    plt.title(f"{name} - Validation Confusion Matrix")
    plt.tight_layout()
    plt.savefig(
        "results/" + name.lower().replace(" ", "_")
        + "_validation_confusion_matrix.png",
        dpi=150,
        bbox_inches="tight"
    )
    plt.close()

# Select model with highest validation Macro F1
best_name = max(
    results,
    key=lambda name: results[name]["macro_f1"]
)

best_model = results[best_name]["model"]

# Save the selected model
joblib.dump(best_model, "models/ticket_classifier_v2.joblib")

print("\n===== FINAL VALIDATION RESULTS =====")

for name, result in results.items():
    print(
        f"{name}: Accuracy={result['accuracy']:.4f}, "
        f"Macro F1={result['macro_f1']:.4f}"
    )

print(f"\nBest model: {best_name}")
print("Saved as ticket_classifier_v2.joblib")