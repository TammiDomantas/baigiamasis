from pathlib import Path
import joblib
import json
import numpy as np

# file paths
BASE_DIR = Path(__file__).resolve().parent
MODEL_DIR = BASE_DIR.parent / "ticket-classifier" / "models"
CONFIG_PATH = MODEL_DIR / "classifier_config.json"

# load classifier config
with open(CONFIG_PATH, "r") as file:
    config = json.load(file)

MODEL_PATH = MODEL_DIR / config["model"]
THRESHOLD = float(config["threshold"])

# load trained classification model
model = joblib.load(MODEL_PATH)


def classify_ticket(title: str, description: str) -> tuple[str, float, bool]:
    # combine ticket title and description
    text = f"{title}. {description}"
    # predict ticket category
    prediction = model.predict([text])[0]
    # calculate highest SVM decision score
    decision_scores = model.decision_function([text])
    score = float(np.max(decision_scores))

    # check classification reliability
    reliable = score >= THRESHOLD
    return str(prediction), score, reliable # return predicted category, svm score and if it's reliable