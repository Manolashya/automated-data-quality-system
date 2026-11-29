import pandas as pd
import pytest

from src.history.risk_mitigation_recommender import (
    RECOMMENDATION_COLUMNS,
    prioritize_mitigation_recommendations,
)


def make_risk_result(**overrides):
    result = {
        "dataset_name": "customers.csv",
        "risk_score": 60,
        "risk_level": "High",
        "factors": [
            {
                "factor": "Missing-value threshold exceeded",
                "points": 20,
            },
            {
                "factor": "Duplicate-row threshold exceeded",
                "points": 15,
            },
        ],
        "recommendations": [
            "Investigate missing fields.",
            "Review duplicate records.",
        ],
    }
    result.update(overrides)
    return result


def test_prioritizes_recommendations_by_score():
    result = prioritize_mitigation_recommendations(
        make_risk_result()
    )

    assert len(result) == 2
    assert result.iloc[0]["recommendation"] == (
        "Investigate missing fields."
    )
    assert result.iloc[0]["priority_score"] == 26
    assert result.iloc[0]["priority"] == "High"


@pytest.mark.parametrize(
    ("factor_points", "risk_score", "expected"),
    [
        (25, 60, "Urgent"),
        (15, 60, "High"),
        (5, 60, "Medium"),
        (0, 0, "Low"),
    ],
)
def test_assigns_priority_levels(
    factor_points,
    risk_score,
    expected,
):
    result = prioritize_mitigation_recommendations(
        make_risk_result(
            risk_score=risk_score,
            factors=[{
                "factor": "Test factor",
                "points": factor_points,
            }],
            recommendations=["Test recommendation"],
        )
    )

    assert result.iloc[0]["priority"] == expected


def test_priority_score_uses_factor_and_overall_risk():
    result = prioritize_mitigation_recommendations(
        make_risk_result()
    )

    assert result.iloc[0]["priority_score"] == 26
    assert result.iloc[1]["priority_score"] == 21


def test_excludes_existing_pending_actions():
    actions = pd.DataFrame([{
        "dataset_name": "customers.csv",
        "recommendation": "Investigate missing fields.",
        "status": "Pending",
    }])

    result = prioritize_mitigation_recommendations(
        make_risk_result(),
        actions,
    )

    assert len(result) == 1
    assert result.iloc[0]["recommendation"] == (
        "Review duplicate records."
    )


def test_excludes_existing_in_progress_actions():
    actions = pd.DataFrame([{
        "dataset_name": "customers.csv",
        "recommendation": "Investigate missing fields.",
        "status": "In Progress",
    }])

    result = prioritize_mitigation_recommendations(
        make_risk_result(),
        actions,
    )

    assert len(result) == 1


def test_completed_actions_can_be_recommended_again():
    actions = pd.DataFrame([{
        "dataset_name": "customers.csv",
        "recommendation": "Investigate missing fields.",
        "status": "Completed",
    }])

    result = prioritize_mitigation_recommendations(
        make_risk_result(),
        actions,
    )

    assert len(result) == 2


def test_same_recommendation_for_another_dataset_is_not_excluded():
    actions = pd.DataFrame([{
        "dataset_name": "orders.csv",
        "recommendation": "Investigate missing fields.",
        "status": "Pending",
    }])

    result = prioritize_mitigation_recommendations(
        make_risk_result(),
        actions,
    )

    assert len(result) == 2


def test_healthy_dataset_gets_general_monitoring_priority():
    result = prioritize_mitigation_recommendations({
        "dataset_name": "customers.csv",
        "risk_score": 0,
        "factors": [],
        "recommendations": [
            "Continue monitoring quality scores."
        ],
    })

    assert len(result) == 1
    assert result.iloc[0]["priority"] == "Low"
    assert result.iloc[0]["factor"] == (
        "General quality monitoring"
    )


def test_empty_recommendations_return_empty_dataframe():
    result = prioritize_mitigation_recommendations(
        make_risk_result(
            factors=[],
            recommendations=[],
        )
    )

    assert result.empty
    assert list(result.columns) == RECOMMENDATION_COLUMNS


def test_rejects_mismatched_factors_and_recommendations():
    with pytest.raises(ValueError, match="matching recommendation"):
        prioritize_mitigation_recommendations(
            make_risk_result(recommendations=["Only one"])
        )


def test_rejects_invalid_risk_score():
    with pytest.raises(ValueError, match="between 0 and 100"):
        prioritize_mitigation_recommendations(
            make_risk_result(risk_score=150)
        )


def test_rejects_non_dataframe_existing_actions():
    with pytest.raises(TypeError, match="existing_actions"):
        prioritize_mitigation_recommendations(
            make_risk_result(),
            [],
        )


def test_rejects_existing_actions_with_missing_columns():
    with pytest.raises(ValueError, match="missing required columns"):
        prioritize_mitigation_recommendations(
            make_risk_result(),
            pd.DataFrame({"status": ["Pending"]}),
        )


def test_does_not_modify_existing_actions():
    actions = pd.DataFrame([{
        "dataset_name": "customers.csv",
        "recommendation": "Another action",
        "status": "Pending",
    }])

    original = actions.copy(deep=True)

    prioritize_mitigation_recommendations(
        make_risk_result(),
        actions,
    )

    pd.testing.assert_frame_equal(actions, original)
