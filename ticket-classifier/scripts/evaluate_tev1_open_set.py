"""Evaluate Tev1 with an explicit unsupported category, separately from the original five-option experiment."""
from pathlib import Path
import argparse
import hashlib
import json
import math
import platform
import sys
from time import perf_counter
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener, ProxyHandler

import numpy as np
import pandas as pd
import sklearn
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score

ROOT = Path(__file__).resolve().parents[1]
BASE_URL = "http://127.0.0.1:11434"
MODELS = {
    "tev1": "tev1:0.8b",
}
LABELS = {
    "it": "IT problemos",
    "electrical": "Elektros ir apšvietimo problemos",
    "equipment": "Įranga ir prietaisai",
    "building": "Pastatų priežiūra ir remontas",
    "hvac": "Šildymas ir vėdinimas",
    "other": "unknown",
}
# Preserve baseline category definitions and add just one explicit unsupported option.
# No example tickets, expected labels, IDs or diagnostic writing styles are sent.
QUESTION = {
    "type": "choice",
    "instructions": "Which technical support category best describes the main problem reported in this ticket? Choose other if none of the five technical categories applies.",
    "criteria": {
        "it": "Computers, software, information systems, networks and IT peripherals.",
        "electrical": "Electrical supply, wiring, outlets, circuits and lighting.",
        "equipment": "Malfunctions of non-IT equipment, appliances, machinery or portable devices.",
        "building": "Physical building maintenance, structural damage, doors, windows and plumbing.",
        "hvac": "Heating, ventilation, air conditioning and indoor climate control systems.",
        "other": "Requests outside the five technical support categories, including nontechnical and administrative matters.",
    },
}
# Direct loopback requests only, independent of configured internet proxies.
OPENER = build_opener(ProxyHandler({}))


def ratio(n, d):
    return float(n / d) if d else None


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def request_json(path, timeout, body=None):
    data = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
    request = Request(BASE_URL + path, data=data, headers={"Content-Type": "application/json"})
    try:
        with OPENER.open(request, timeout=timeout) as response:
            return json.load(response)
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Ollama HTTP {exc.code}: {detail}") from exc
    except (URLError, TimeoutError) as exc:
        raise RuntimeError(f"Local Ollama request failed: {exc}") from exc


def classify(text, model, timeout):
    start = perf_counter()
    response = request_json("/v1/systemone", timeout, {
        "model": model,
        "state": text,
        "questions": {"category": QUESTION},
        "keep_alive": "10m",
    })
    elapsed = (perf_counter() - start) * 1000
    answer = response["answers"]["category"]
    if answer.get("type") != "choice":
        raise ValueError(f"Ollama returned unexpected answer type: {answer}")
    choice = answer["choice"]
    probabilities = answer["probabilities"]
    if choice not in LABELS or set(probabilities) != set(LABELS):
        raise ValueError(f"Ollama did not return the six expected options: {answer}")
    probabilities = {key: float(value) for key, value in probabilities.items()}
    if not all(math.isfinite(p) and 0 <= p <= 1 for p in probabilities.values()):
        raise ValueError(f"Invalid probabilities: {probabilities}")
    if abs(sum(probabilities.values()) - 1) > 0.02:
        raise ValueError(f"Probabilities do not sum to approximately one: {probabilities}")
    # Rejection score is the chosen category's probability, not entropy/confidence.
    # A model's choice normally equals the maximum-probability option.
    return {
        "predicted_category": LABELS[choice],
        "probability_score": probabilities[choice],
        "choice_is_max_probability": probabilities[choice] >= max(probabilities.values()) - 0.0001,
        "model_confidence": answer.get("confidence"),
        "inference_ms": elapsed,
        **{f"prob_{key}": p for key, p in probabilities.items()},
    }


def predict_dataset(df, model, timeout, split, partial_path):
    records = []
    start = perf_counter()
    try:
        for i, ticket in enumerate(df.to_dict("records"), 1):
            records.append({**ticket, **classify(ticket["text"], model, timeout)})
            if i == 1 or i % 10 == 0 or i == len(df):
                elapsed = perf_counter() - start
                remaining = elapsed / i * (len(df) - i)
                print(f"{split}: {i}/{len(df)} | elapsed {elapsed:.1f}s | "
                      f"estimated remaining {remaining:.1f}s", flush=True)
    finally:
        if records:
            pd.DataFrame(records).to_csv(partial_path, index=False, encoding="utf-8-sig")
    return pd.DataFrame(records)


def outcomes(df, threshold):
    y = df.target_category.to_numpy()
    pred = df.predicted_category.to_numpy()
    known = y != "unknown"
    correct = known & (pred == y)
    accepted = ((pred != "unknown") & (df.probability_score.to_numpy() >= threshold)
                if threshold is not None else np.zeros(len(df), dtype=bool))
    return {
        "correct_accepted": int((accepted & correct).sum()),
        "incorrect_supported_accepted": int((accepted & known & ~correct).sum()),
        "unsupported_accepted": int((accepted & ~known).sum()),
        "supported_rejected": int((~accepted & known).sum()),
        "unsupported_rejected": int((~accepted & ~known).sum()),
        "total_accepted": int(accepted.sum()),
        "manual_review": int((~accepted).sum()),
        "accepted_accuracy": ratio((accepted & correct).sum(), accepted.sum()),
        "overall_coverage": ratio(accepted.sum(), len(df)),
        "supported_coverage": ratio((known & accepted).sum(), known.sum()),
        "correctly_automated_supported_rate": ratio((correct & accepted).sum(), known.sum()),
        "unsupported_rejection_rate": ratio((~known & ~accepted).sum(), (~known).sum()),
    }, known, correct, accepted


def choose_threshold(validation):
    # Same selection rule as the original LR/SVM experiments; only validation labels used.
    rows = []
    for threshold in np.arange(11) / 10:
        stats, *_ = outcomes(validation, threshold)
        rows.append({"threshold": float(threshold), **stats})
    calibration = pd.DataFrame(rows)
    eligible = calibration[
        (calibration.unsupported_accepted == 0)
        & (calibration.accepted_accuracy >= 0.91)
        & (calibration.total_accepted > 0)
    ].sort_values(["correct_accepted", "accepted_accuracy", "threshold"],
                  ascending=[False, False, True])
    return (None if eligible.empty else float(eligible.iloc[0].threshold)), calibration


def read_dataset(path, diagnostic=False):
    df = pd.read_csv(path, encoding="utf-8-sig", keep_default_na=False)
    required = {"text", "target_category"}
    if diagnostic:
        required |= {"ticket_id", "title", "description", "writing_style"}
    if not required.issubset(df) or df.empty or df.text.str.strip().eq("").any():
        raise ValueError(f"Invalid dataset: {path}")
    if set(df.target_category) - set(LABELS.values()) - {"unknown"}:
        raise ValueError(f"Unexpected category: {path}")
    if diagnostic and (
        df.ticket_id.duplicated().any()
        or not df.text.eq(df.title + ". " + df.description).all()
    ):
        raise ValueError("Invalid diagnostic IDs or ticket text format.")
    if set(df.target_category) != set(LABELS.values()) | {"unknown"}:
        raise ValueError(f"All five categories and unknown must appear in {path}")
    return df


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="tev1", choices=MODELS)
    parser.add_argument("--smoke", action="store_true", help="Run a few separate sample tickets only.")
    parser.add_argument("--timeout", type=float, default=180, help="Seconds allowed per request.")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results")
    parser.add_argument("--dataset", type=Path, default=ROOT / "datasets" / "diagnostic_v1.csv")
    parser.add_argument("--validation", type=Path, default=ROOT / "datasets" / "manual_validation.csv")
    args = parser.parse_args()
    model = MODELS[args.model]
    version = request_json("/api/version", args.timeout)["version"]
    entries = request_json("/api/tags", args.timeout)["models"]
    identity = next((entry for entry in entries if entry.get("name") == model or entry.get("model") == model), None)
    if identity is None:
        raise RuntimeError(f"Install the local model first: ollama pull {model}")
    print(f"Ollama version: {version}\nModel: {model}\nID: {identity.get('digest')}", flush=True)

    # Exclude first request from warm timing.
    print("Warming up model (this may take longer)...", flush=True)
    warmup = classify("The corridor ceiling light will not turn on.", model, args.timeout)
    print(f"Warm-up request: {warmup['inference_ms']:.1f} ms", flush=True)
    if args.smoke:
        examples = [
            ("IT problemos", "The workstation cannot connect to the shared network."),
            ("Įranga ir prietaisai", "The staff kitchen toaster will not heat up."),
            ("Šildymas ir vėdinimas", "Cold air continues to come from the office heating vent."),
            ("unknown", "Could you advise me on the company policy for parental leave?"),
            ("unknown", "I would like to nominate my colleague for an employee award."),
        ]
        times = []
        for expected, ticket in examples:
            result = classify(ticket, model, args.timeout)
            times.append(result["inference_ms"])
            print(f"\nTicket: {ticket}\nExpected: {expected}\n"
                  f"Predicted: {result['predicted_category']}\n"
                  f"Score: {result['probability_score']:.4f}\n"
                  f"Inference: {result['inference_ms']:.1f} ms", flush=True)
        print(f"\nMean warm request time: {np.mean(times):.1f} ms")
        print(f"Estimated 225-ticket run: {np.mean(times)*225/60000:.1f} minutes (rough estimate).")
        print("Smoke test completed. No diagnostic results were written.")
        return

    validation = read_dataset(args.validation)
    diagnostic = read_dataset(args.dataset, diagnostic=True)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    prefix = args.output_dir / f"{args.dataset.stem}_{args.model}_open_set"
    validation_partial = Path(f"{prefix}_validation_partial.csv")
    diagnostic_partial = Path(f"{prefix}_predictions_partial.csv")
    validation_pred = predict_dataset(validation, model, args.timeout, "Validation", validation_partial)
    validation_direct, *_ = outcomes(validation_pred, 0.0)
    threshold, calibration = choose_threshold(validation_pred)
    calibration.to_csv(f"{prefix}_threshold_validation.csv", index=False, encoding="utf-8-sig")
    validation_pred.to_csv(f"{prefix}_validation_predictions.csv", index=False, encoding="utf-8-sig")
    print("Validation with explicit other only:", json.dumps(validation_direct), flush=True)
    print(f"Selected probability threshold: {threshold}", flush=True)
    if threshold is None:
        print("No eligible threshold. Raw and explicit-other-only metrics will still be reported; threshold mode sends all tickets to review.", flush=True)

    predictions = predict_dataset(diagnostic, model, args.timeout, "Diagnostic", diagnostic_partial)
    direct_stats, *_ = outcomes(predictions, 0.0)
    stats, known, correct, accepted = outcomes(predictions, threshold)
    labels = sorted(label for label in LABELS.values() if label != "unknown")
    all_labels = labels + ["unknown"]
    y = predictions.target_category.to_numpy()
    pred = predictions.predicted_category.to_numpy()
    report = classification_report(y[known], pred[known], labels=labels, output_dict=True, zero_division=0)
    per_category = pd.DataFrame([{
        "category": label,
        "support": int((y == label).sum()),
        "raw_correct": int(((y == label) & correct).sum()),
        "precision": report[label]["precision"],
        "recall": report[label]["recall"],
        "f1": report[label]["f1-score"],
        "correct_accepted": int(((y == label) & correct & accepted).sum()),
        "incorrect_accepted": int(((y == label) & ~correct & accepted).sum()),
        "rejected": int(((y == label) & ~accepted).sum()),
    } for label in labels])
    # Include the unsupported prediction column, so errors on known tickets are not dropped.
    cm_all = pd.DataFrame(confusion_matrix(y, pred, labels=all_labels), index=all_labels, columns=all_labels)
    cm_all.index.name = "expected_category"
    cm = cm_all.loc[labels, all_labels]
    per_style = []
    for style in sorted(predictions.writing_style.unique()):
        match = predictions.writing_style.eq(style).to_numpy()
        valid = match & known
        per_style.append({
            "writing_style": style, "supported": int(valid.sum()),
            "raw_correct": int((valid & correct).sum()),
            "raw_accuracy": ratio((valid & correct).sum(), valid.sum()),
            "correct_accepted": int((valid & correct & accepted).sum()),
            "incorrect_accepted": int((valid & ~correct & accepted).sum()),
            "unknown_accepted": int((match & ~known & accepted).sum()),
            "manual_review": int((match & ~accepted).sum()),
        })
    predictions = predictions.assign(
        correct=correct, accepted=accepted,
        explicit_unknown=(pred == "unknown"),
        direct_accepted=(pred != "unknown"),
        classification_status=np.where(accepted, "completed", "manual_review"),
        final_category=np.where(accepted, pred, ""),
    )
    times = predictions.inference_ms
    metrics = {
        "dataset": args.dataset.name, "dataset_sha256": sha256(args.dataset),
        "model": model, "model_digest": identity.get("digest"),
        "model_file_size_bytes": identity.get("size"),
        "ollama_version": version, "scikit_learn_version": sklearn.__version__,
        "platform": platform.platform(),
        "score_method": "chosen_category_probability_with_explicit_unknown",
        "open_set_accuracy": float(accuracy_score(y, pred)),
        "open_set_macro_f1": float(f1_score(y, pred, labels=all_labels, average="macro", zero_division=0)),
        "explicit_unknown_on_supported": int((known & (pred == "unknown")).sum()),
        "explicit_unknown_on_unsupported": int((~known & (pred == "unknown")).sum()),
        "validation_explicit_unknown_only": validation_direct,
        "diagnostic_explicit_unknown_only": direct_stats,
        "threshold": threshold, "threshold_selection_set": args.validation.name,
        "threshold_selection_dataset_sha256": sha256(args.validation),
        "threshold_selection_succeeded": threshold is not None,
        "category_mapping": LABELS, "question": QUESTION,
        "total": len(predictions), "supported": int(known.sum()),
        "unsupported": int((~known).sum()),
        "raw_supported_accuracy": float(accuracy_score(y[known], pred[known])),
        "raw_supported_macro_f1": float(f1_score(y[known], pred[known], labels=labels, average="macro", zero_division=0)),
        **stats,
        "choices_not_max_probability": int((~predictions.choice_is_max_probability).sum()),
        "warmup_request_ms": warmup["inference_ms"],
        "warm_single_ticket_inference_mean_ms": float(times.mean()),
        "warm_single_ticket_inference_median_ms": float(times.median()),
        "warm_single_ticket_inference_p95_ms": float(np.percentile(times, 95)),
    }
    predictions.to_csv(f"{prefix}_predictions.csv", index=False, encoding="utf-8-sig")
    per_category.to_csv(f"{prefix}_per_category.csv", index=False, encoding="utf-8-sig")
    cm.to_csv(f"{prefix}_confusion_matrix.csv", encoding="utf-8-sig")
    cm_all.to_csv(f"{prefix}_six_class_confusion_matrix.csv", encoding="utf-8-sig")
    pd.DataFrame(per_style).to_csv(f"{prefix}_per_style.csv", index=False, encoding="utf-8-sig")
    Path(f"{prefix}_metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    validation_partial.unlink(missing_ok=True)
    diagnostic_partial.unlink(missing_ok=True)
    print("\nPer-category results:\n" + per_category.to_string(index=False))
    print("\nMetrics:\n" + json.dumps(metrics, ensure_ascii=False, indent=2))
    print(f"\nSaved eight results under {args.output_dir}")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, ValueError, KeyError, OSError) as exc:
        print(f"Evaluation failed: {exc}", file=sys.stderr)
        sys.exit(1)
