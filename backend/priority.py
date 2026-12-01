def calculate_priority(
    affected_scope: str,
    work_continuity: str,
    alternative_available: str,
    safety_risk: bool
):

    # determine impact
    if affected_scope in ["department", "organization"]:
        impact = "high"
    elif affected_scope == "multiple":
        impact = "medium"
    else:
        impact = "low"

    # determine urgency
    if work_continuity == "full":
        urgency = "low"

    elif work_continuity == "partial":
        if alternative_available == "yes":
            urgency = "low"
        else:
            urgency = "medium"

    else:
        if alternative_available == "yes":
            urgency = "medium"
        else:
            urgency = "high"

    # priority matrix
    matrix = {
        "low": {
            "low": "low",
            "medium": "low",
            "high": "medium"
        },
        "medium": {
            "low": "low",
            "medium": "medium",
            "high": "high"
        },
        "high": {
            "low": "medium",
            "medium": "high",
            "high": "critical"
        }
    }

    priority = matrix[impact][urgency]

    # safety override
    if safety_risk:
        priority = "critical"
        urgency = "high"

    return impact, urgency, priority