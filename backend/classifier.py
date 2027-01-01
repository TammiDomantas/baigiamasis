from pathlib import Path
from functools import lru_cache
import joblib
import json
import numpy as np

# file paths
BASE_DIR = Path(__file__).resolve().parent
MODEL_DIR = BASE_DIR.parent / "ticket-classifier" / "models" / "expanded_svm"
CONFIG_PATH = MODEL_DIR / "classifier_config.json"

# load and cache classification model
@lru_cache(maxsize=1)
def load_classifier():
    with open(CONFIG_PATH, "r", encoding="utf-8") as file:
        config = json.load(file)
    model_path = MODEL_DIR / config["model"]
    threshold = float(config["threshold"])
    model = joblib.load(model_path)

    return model, threshold


def classify_ticket(
    title: str,
    description: str
) -> tuple[str, float, bool]:

    # retrieve classification model
    model, threshold = load_classifier()

    # combine ticket title and description
    text = f"{title}. {description}"

    # predict ticket category
    prediction = model.predict([text])[0]

    # calculate highest SVM decision score
    decision_scores = model.decision_function([text])
    score = float(np.max(decision_scores))

    # check reliability
    reliable = score >= threshold

    return str(prediction), score, reliable