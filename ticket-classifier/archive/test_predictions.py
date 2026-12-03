from pathlib import Path
import os

# Resolve data and output paths relative to the classifier project.
os.chdir(Path(__file__).resolve().parents[1])

import joblib

model = joblib.load("archive/ticket_classifier.joblib")

tickets = [
    "My computer keeps restarting and I cannot open any programs.",
    "The ceiling lights in the hallway keep flickering.",
    "The air conditioning system is not cooling the office.",
    "The printer is making strange noises and won't print.",
    "There is water leaking from a pipe under the sink.",
    "The power outlet in the meeting room has stopped working.",
    "The office door handle is broken and won't close properly.",
    "The Wi-Fi connection keeps dropping throughout the building.",
    "The elevator is stuck between floors.",
    "The heating system is making loud noises and the radiators are cold."
]

for ticket, prediction in zip(tickets, model.predict(tickets)):
    print(f"\nTicket: {ticket}")
    print(f"Predicted category: {prediction}")
