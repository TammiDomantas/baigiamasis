import sys
from pathlib import Path

# make backend modules available to this script
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import csv
from priority import calculate_priority


# id, scenario, scope, continuity, alternative, safety,
# expected impact, expected urgency, expected priority

test_cases = [
    (
        "T01", "Computer malfunction, spare computer available",
        "individual", "full", "yes", False,
        "low", "low", "low"
    ),
    (
        "T02", "Computer malfunction, work completely stopped",
        "individual", "none", "no", False,
        "low", "high", "medium"
    ),
    (
        "T03", "Several employees experiencing computer problems",
        "multiple", "partial", "no", False,
        "medium", "medium", "medium"
    ),
    (
        "T04", "Several employees unable to work",
        "multiple", "none", "no", False,
        "medium", "high", "high"
    ),
    (
        "T05", "Department experiencing computer problems",
        "department", "partial", "no", False,
        "high", "medium", "high"
    ),
    (
        "T06", "Entire department unable to work",
        "department", "none", "no", False,
        "high", "high", "critical"
    ),
    (
        "T07", "Organization-wide network failure",
        "organization", "none", "no", False,
        "high", "high", "critical"
    ),
    (
        "T08", "Computer emitting smoke",
        "individual", "partial", "yes", True,
        "low", "high", "critical"
    ),
    (
        "T09", "Department equipment failure, alternative available",
        "department", "full", "yes", False,
        "high", "low", "medium"
    ),
    (
        "T10", "Primary equipment unavailable, alternative available",
        "multiple", "none", "yes", False,
        "medium", "medium", "medium"
    ),
    (
        "T11", "Minor equipment malfunction affecting several employees",
        "multiple", "full", "not_applicable", False,
        "medium", "low", "low"
    ),
    (
        "T12", "Individual employee experiencing partial disruption",
        "individual", "partial", "not_applicable", False,
        "low", "medium", "low"
    )
]

results = []
passed_count = 0

# execute scenario tests
for case in test_cases:

    (
        test_id, scenario, scope, continuity, alternative, safety,
        expected_impact, expected_urgency, expected_priority
    ) = case

    # calculate actual results
    impact, urgency, priority = calculate_priority(
        scope,
        continuity,
        alternative,
        safety
    )

    # compare expected and actual results
    passed = (
        impact == expected_impact
        and urgency == expected_urgency
        and priority == expected_priority
    )

    if passed:
        passed_count += 1

    status = "PASS" if passed else "FAIL"

    # display test results
    print(f"{test_id}: {scenario}")
    print(
        f"Expected: {expected_impact}, "
        f"{expected_urgency}, {expected_priority}"
    )
    print(f"Actual:   {impact}, {urgency}, {priority}")
    print(f"Result:   {status}")
    print("-" * 60)

    # store test results
    results.append({
        "test_id": test_id,
        "scenario": scenario,
        "affected_scope": scope,
        "work_continuity": continuity,
        "alternative_available": alternative,
        "safety_risk": safety,
        "expected_impact": expected_impact,
        "actual_impact": impact,
        "expected_urgency": expected_urgency,
        "actual_urgency": urgency,
        "expected_priority": expected_priority,
        "actual_priority": priority,
        "result": status
    })

# export results to CSV
output_path = Path(__file__).resolve().parent / "results" / "priority_test_results.csv"
output_path.parent.mkdir(parents=True, exist_ok=True)

with open(output_path, "w", newline="", encoding="utf-8") as file:
    writer = csv.DictWriter(file, fieldnames=results[0].keys())
    writer.writeheader()
    writer.writerows(results)

# display testing summary
total = len(test_cases)

print("\n=== PRIORITY TESTING SUMMARY ===")
print(f"Total tests: {total}")
print(f"Passed: {passed_count}")
print(f"Failed: {total - passed_count}")
print(f"Pass rate: {passed_count / total * 100:.2f}%")
print(f"Results saved to: {output_path}")

# report failure through exit code
if passed_count != total:
    raise SystemExit(1)