from pathlib import Path
import argparse
import hashlib
import json
from time import perf_counter
import warnings
import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score

ROOT = Path(__file__).resolve().parents[1]


def ratio(numerator, denominator):
    return float(numerator / denominator) if denominator else None


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", type=Path, default=ROOT / "models")
    parser.add_argument("--dataset", type=Path, default=ROOT / "datasets" / "diagnostic_v1.csv")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    config = json.loads((args.model_dir / "classifier_config.json").read_text(encoding="utf-8"))
    model_path = args.model_dir / config["model"]
    threshold = float(config["threshold"])
    if config["score_method"] != "max_decision_function":
        raise ValueError("This script expects the deployed SVM decision function score.")

    start = perf_counter()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        model = joblib.load(model_path)
    load_seconds = perf_counter() - start
    for warning in caught:
        print("Model loading warning:", warning.message)

    df = pd.read_csv(args.dataset, encoding="utf-8", keep_default_na=False)
    required = {"ticket_id", "title", "description", "text", "target_category", "writing_style"}
    if not required.issubset(df.columns):
        raise ValueError(f"Dataset missing fields: {required - set(df.columns)}")
    if df.empty or df.ticket_id.duplicated().any() or df.text.str.strip().eq("").any():
        raise ValueError("Dataset must have nonempty text and unique ticket IDs.")
    if not df.text.eq(df.title + ". " + df.description).all():
        raise ValueError("Text must match the backend title + '. ' + description format.")
    if type(model.named_steps["classifier"]).__name__ != "LinearSVC":
        raise ValueError("The evaluation expects the frozen LinearSVC pipeline.")

    labels = sorted(str(label) for label in model.classes_)
    if set(df.target_category) - set(labels) - {"unknown"}:
        raise ValueError("Unexpected target category.")
    known = df.target_category.ne("unknown").to_numpy()
    unknown = ~known

    # Warm up on neutral text without modifying model or its parameters.
    model.predict(["Warmup. Diagnostic inference timing."])
    model.decision_function(["Warmup. Diagnostic inference timing."])

    predictions, scores, elapsed_ms = [], [], []
    for value in df.text:
        # Match the deployed classifier: predict a category and separately obtain its max score.
        start = perf_counter()
        predictions.append(str(model.predict([value])[0]))
        scores.append(float(np.max(model.decision_function([value])[0])))
        elapsed_ms.append((perf_counter() - start) * 1000)

    pred = np.asarray(predictions)
    scores = np.asarray(scores)
    y = df.target_category.to_numpy()
    accepted = scores >= threshold
    correct = known & (pred == y)

    correct_accepted = int((accepted & correct).sum())
    incorrect_accepted = int((accepted & known & ~correct).sum())
    unknown_accepted = int((accepted & unknown).sum())
    known_rejected = int((~accepted & known).sum())
    unknown_rejected = int((~accepted & unknown).sum())

    report = classification_report(y[known], pred[known], labels=labels, output_dict=True, zero_division=0)
    per_category = pd.DataFrame([
        {
            "category": label,
            "support": int((y == label).sum()),
            "raw_correct": int(((y == label) & correct).sum()),
            "precision": float(report[label]["precision"]),
            "recall": float(report[label]["recall"]),
            "f1": float(report[label]["f1-score"]),
            "correct_accepted": int(((y == label) & correct & accepted).sum()),
            "incorrect_accepted": int(((y == label) & ~correct & accepted).sum()),
            "rejected": int(((y == label) & ~accepted).sum()),
        }
        for label in labels
    ])
    cm = pd.DataFrame(confusion_matrix(y[known], pred[known], labels=labels), index=labels, columns=labels)
    cm.index.name = "expected_category"
    results = df.assign(
        predicted_category=pred,
        decision_score=scores,
        correct=correct,
        accepted=accepted,
        classification_status=np.where(accepted, "completed", "manual_review"),
        final_category=np.where(accepted, pred, ""),
        inference_ms=elapsed_ms,
    )
    per_style = []
    for style in sorted(df.writing_style.unique()):
        match = df.writing_style.eq(style).to_numpy()
        valid = match & known
        per_style.append({
            "writing_style": style,
            "supported": int(valid.sum()),
            "raw_correct": int((valid & correct).sum()),
            "raw_accuracy": ratio((valid & correct).sum(), valid.sum()),
            "correct_accepted": int((valid & correct & accepted).sum()),
            "incorrect_accepted": int((valid & ~correct & accepted).sum()),
            "unknown_accepted": int((match & unknown & accepted).sum()),
            "manual_review": int((match & ~accepted).sum()),
        })

    metrics = {
        "dataset": args.dataset.name,
        "dataset_sha256": sha256(args.dataset),
        "model": model_path.name,
        "model_sha256": sha256(model_path),
        "scikit_learn_version": sklearn.__version__,
        "model_loading_warnings": [str(w.message) for w in caught],
        "threshold": threshold,
        "total": len(df),
        "supported": int(known.sum()),
        "unsupported": int(unknown.sum()),
        "raw_supported_accuracy": float(accuracy_score(y[known], pred[known])),
        "raw_supported_macro_f1": float(f1_score(y[known], pred[known], labels=labels, average="macro", zero_division=0)),
        "correct_accepted": correct_accepted,
        "incorrect_supported_accepted": incorrect_accepted,
        "unsupported_accepted": unknown_accepted,
        "supported_rejected": known_rejected,
        "unsupported_rejected": unknown_rejected,
        "total_accepted": int(accepted.sum()),
        "manual_review": int((~accepted).sum()),
        "accepted_accuracy": ratio(correct_accepted, accepted.sum()),
        "overall_coverage": ratio(accepted.sum(), len(df)),
        "supported_coverage": ratio((known & accepted).sum(), known.sum()),
        "correctly_automated_supported_rate": ratio(correct_accepted, known.sum()),
        "unsupported_rejection_rate": ratio(unknown_rejected, unknown.sum()),
        "model_load_seconds": load_seconds,
        "warm_single_ticket_inference_mean_ms": float(np.mean(elapsed_ms)),
        "warm_single_ticket_inference_median_ms": float(np.median(elapsed_ms)),
        "warm_single_ticket_inference_p95_ms": float(np.percentile(elapsed_ms, 95)),
    }

    prefix = args.output_dir / f"{args.dataset.stem}_svm"
    results.to_csv(f"{prefix}_predictions.csv", index=False, encoding="utf-8-sig")
    per_category.to_csv(f"{prefix}_per_category.csv", index=False, encoding="utf-8-sig")
    cm.to_csv(f"{prefix}_confusion_matrix.csv", encoding="utf-8-sig")
    pd.DataFrame(per_style).to_csv(f"{prefix}_per_style.csv", index=False, encoding="utf-8-sig")
    Path(f"{prefix}_metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\nPer-category results:")
    print(per_category.to_string(index=False))
    print("\nMetrics:")
    print(json.dumps(metrics, ensure_ascii=False, indent=2))
    print(f"\nSaved five diagnostic output files under {args.output_dir}")


if __name__ == "__main__":
    main()
