import pandas as pd


RECOMMENDATION_COLUMNS = [
    "dataset_name",
    "factor",
    "factor_points",
    "recommendation",
    "priority_score",
    "priority",
    "priority_reason",
]

EXISTING_ACTION_COLUMNS = [
    "dataset_name",
    "recommendation",
    "status",
]


def _get_priority(score):
    """Convert a priority score into a readable priority."""

    if score >= 30:
        return "Urgent"
    if score >= 20:
        return "High"
    if score >= 10:
        return "Medium"
    return "Low"


def prioritize_mitigation_recommendations(
    risk_result,
    existing_actions=None,
):
    """
    Rank mitigation recommendations using factor points and overall risk.

    Open recommendations are excluded when an equivalent Pending or
    In Progress action already exists for the same dataset.
    """

    if not isinstance(risk_result, dict):
        raise TypeError("risk_result must be a dictionary")

    dataset_name = risk_result.get("dataset_name")

    if not isinstance(dataset_name, str) or not dataset_name.strip():
        raise ValueError("A valid dataset_name is required")

    try:
        risk_score = float(risk_result["risk_score"])
    except (KeyError, TypeError, ValueError):
        raise ValueError("risk_score must be numeric")

    if not 0 <= risk_score <= 100:
        raise ValueError("risk_score must be between 0 and 100")

    factors = risk_result.get("factors")
    recommendations = risk_result.get("recommendations")

    if not isinstance(factors, list):
        raise TypeError("factors must be a list")

    if not isinstance(recommendations, list):
        raise TypeError("recommendations must be a list")

    for recommendation in recommendations:
        if not isinstance(recommendation, str):
            raise TypeError("Each recommendation must be a string")

        if not recommendation.strip():
            raise ValueError("Recommendations cannot be empty")

    if factors and len(factors) != len(recommendations):
        raise ValueError(
            "Each risk factor must have a matching recommendation"
        )

    if not factors and recommendations:
        factor_data = [
            {
                "factor": "General quality monitoring",
                "points": 0,
            }
            for _ in recommendations
        ]
    else:
        factor_data = factors

    if existing_actions is None:
        existing_actions = pd.DataFrame(
            columns=EXISTING_ACTION_COLUMNS
        )

    if not isinstance(existing_actions, pd.DataFrame):
        raise TypeError("existing_actions must be a pandas DataFrame")

    missing_columns = [
        column
        for column in EXISTING_ACTION_COLUMNS
        if column not in existing_actions.columns
    ]

    if missing_columns:
        raise ValueError(
            "existing_actions is missing required columns: "
            + ", ".join(missing_columns)
        )

    open_actions = existing_actions[
        existing_actions["status"].isin(["Pending", "In Progress"])
    ]

    open_recommendations = {
        (str(row["dataset_name"]).strip(), row["recommendation"])
        for _, row in open_actions.iterrows()
    }

    results = []
    seen_recommendations = set()

    for factor, recommendation in zip(
        factor_data,
        recommendations,
    ):
        if not isinstance(factor, dict):
            raise TypeError("Each factor must be a dictionary")

        factor_name = factor.get("factor")

        if not isinstance(factor_name, str) or not factor_name.strip():
            raise ValueError("Each factor must have a valid name")

        try:
            factor_points = float(factor["points"])
        except (KeyError, TypeError, ValueError):
            raise ValueError("Factor points must be numeric")

        if not 0 <= factor_points <= 100:
            raise ValueError("Factor points must be between 0 and 100")

        recommendation_key = (dataset_name.strip(), recommendation)

        if recommendation_key in seen_recommendations:
            continue

        seen_recommendations.add(recommendation_key)

        if recommendation_key in open_recommendations:
            continue

        priority_score = round(
            factor_points + (risk_score * 0.1),
            2,
        )

        priority = _get_priority(priority_score)

        results.append({
            "dataset_name": dataset_name.strip(),
            "factor": factor_name.strip(),
            "factor_points": round(factor_points, 2),
            "recommendation": recommendation,
            "priority_score": priority_score,
            "priority": priority,
            "priority_reason": (
                f"{factor_name.strip()} contributes "
                f"{factor_points:.2f} risk points; "
                f"overall risk contributes "
                f"{risk_score * 0.1:.2f} priority points."
            ),
        })

    results.sort(
        key=lambda item: (
            -item["priority_score"],
            -item["factor_points"],
            item["recommendation"],
        )
    )

    return pd.DataFrame(
        results,
        columns=RECOMMENDATION_COLUMNS,
    )
