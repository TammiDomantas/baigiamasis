import csv
import random
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT / "datasets" / "fmucd_review_candidates.csv"

TARGETS = {
    "Įranga ir prietaisai": 80,
    "Elektros ir apšvietimo problemos": 15,
    "Pastatų priežiūra ir remontas": 15,
    "Šildymas ir vėdinimas": 15,
}

with FILE.open("r", encoding="utf-8-sig", newline="") as f:
    reader = csv.DictReader(f)
    fields = reader.fieldnames
    rows = list(reader)


def save():
    temporary = FILE.with_suffix(".tmp")

    with temporary.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    temporary.replace(FILE)


def show_summary():
    print("\nReview summary:")

    decisions = Counter(
        row["review_decision"] or "pending"
        for row in rows
    )

    for decision, count in decisions.items():
        print(f"{decision}: {count}")

    print("\nApproved per category:")

    for category, target in TARGETS.items():
        count = sum(
            row["review_decision"] == "approved"
            and row["reviewed_category"] == category
            for row in rows
        )
        print(f"{category}: {count}/{target}")


def review():
    rng = random.Random(42)

    for category, target in TARGETS.items():
        approved = sum(
            row["review_decision"] == "approved"
            and row["reviewed_category"] == category
            for row in rows
        )

        candidates = [
            row for row in rows
            if row["proposed_category"] == category
            and not row["review_decision"].strip()
        ]

        rng.shuffle(candidates)

        for row in candidates:
            if approved >= target:
                break

            print("\n" + "=" * 70)
            print(f"Category: {category}")
            print(f"Approved: {approved}/{target}")
            print(f"ID: {row['candidate_id']}")
            print(f"Component: {row['source_component']}")
            print("-" * 70)
            print(row["reviewed_text"])
            print("-" * 70)

            while True:
                choice = input(
                    "[A]pprove / [R]eject / [S]kip / [Q]uit: "
                ).strip().lower()

                if choice in {"a", "r", "s", "q"}:
                    break

            if choice == "q":
                return

            if choice == "a":
                row["review_decision"] = "approved"
                approved += 1
            elif choice == "r":
                row["review_decision"] = "rejected"
            else:
                row["review_decision"] = "skipped"

            save()


if __name__ == "__main__":
    try:
        review()
    except KeyboardInterrupt:
        print("\nReview stopped.")
    finally:
        show_summary()