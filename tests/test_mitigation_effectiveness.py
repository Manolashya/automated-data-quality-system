import pandas as pd
import pytest

from src.history.mitigation_effectiveness import (
    EFFECTIVENESS_COLUMNS,
    analyze_mitigation_effectiveness,
)


def make_actions(**overrides):
    action = {
        "action_id": "action-001",
        "dataset_name": "customers.csv",
        "status": "Completed",
        "created_at": "2026-11-01T10:00:00+00:00",
        "updated_at": "2026-11-03T10:00:00+00:00",
    }
    action.update(overrides)
    return pd.DataFrame([action])


def make_history(records=None):
    if records is None:
        records = [
            {
                "timestamp": "2026-11-01T09:00:00+00:00",
                "dataset_name": "customers.csv",
                "risk_score": 60,
            },
            {
                "timestamp": "2026-11-04T10:00:00+00:00",
                "dataset_name": "customers.csv",
                "risk_score": 30,
            },
        ]
    return pd.DataFrame(records)


def test_analyze_detects_improvement():
    result = analyze_mitigation_effectiveness(
        make_actions(),
        make_history(),
    )

    row = result.iloc[0]

    assert row["before_risk_score"] == 60
    assert row["after_risk_score"] == 30
    assert row["risk_reduction"] == 30
    assert row["effectiveness"] == "Improved"


def test_analyze_detects_no_change():
    history = make_history()
    history.loc[1, "risk_score"] = 60

    result = analyze_mitigation_effectiveness(
        make_actions(),
        history,
    )

    assert result.iloc[0]["risk_reduction"] == 0
    assert result.iloc[0]["effectiveness"] == "No Change"


def test_analyze_detects_worsening():
    history = make_history()
    history.loc[1, "risk_score"] = 75

    result = analyze_mitigation_effectiveness(
        make_actions(),
        history,
    )

    assert result.iloc[0]["risk_reduction"] == -15
    assert result.iloc[0]["effectiveness"] == "Worsened"


@pytest.mark.parametrize(
    "status",
    ["Pending", "In Progress"],
)
def test_incomplete_action_is_not_evaluated(status):
    result = analyze_mitigation_effectiveness(
        make_actions(status=status),
        make_history(),
    )

    assert result.iloc[0]["effectiveness"] == "Not Completed"
    assert pd.isna(result.iloc[0]["risk_reduction"])


def test_missing_before_history_returns_insufficient_data():
    history = make_history().iloc[[1]]

    result = analyze_mitigation_effectiveness(
        make_actions(),
        history,
    )

    assert result.iloc[0]["effectiveness"] == "Insufficient Data"


def test_missing_after_history_returns_insufficient_data():
    history = make_history().iloc[[0]]

    result = analyze_mitigation_effectiveness(
        make_actions(),
        history,
    )

    assert result.iloc[0]["effectiveness"] == "Insufficient Data"


def test_analysis_filters_other_datasets():
    history = make_history([
        {
            "timestamp": "2026-11-01T09:00:00+00:00",
            "dataset_name": "orders.csv",
            "risk_score": 90,
        },
        {
            "timestamp": "2026-11-01T09:30:00+00:00",
            "dataset_name": "customers.csv",
            "risk_score": 60,
        },
        {
            "timestamp": "2026-11-04T10:00:00+00:00",
            "dataset_name": "orders.csv",
            "risk_score": 10,
        },
        {
            "timestamp": "2026-11-04T11:00:00+00:00",
            "dataset_name": "customers.csv",
            "risk_score": 30,
        },
    ])

    result = analyze_mitigation_effectiveness(
        make_actions(),
        history,
    )

    assert result.iloc[0]["before_risk_score"] == 60
    assert result.iloc[0]["after_risk_score"] == 30
    assert result.iloc[0]["effectiveness"] == "Improved"


def test_uses_latest_before_and_first_after_assessments():
    history = make_history([
        {
            "timestamp": "2026-11-01T08:00:00+00:00",
            "dataset_name": "customers.csv",
            "risk_score": 80,
        },
        {
            "timestamp": "2026-11-01T09:30:00+00:00",
            "dataset_name": "customers.csv",
            "risk_score": 60,
        },
        {
            "timestamp": "2026-11-04T10:00:00+00:00",
            "dataset_name": "customers.csv",
            "risk_score": 30,
        },
        {
            "timestamp": "2026-11-05T10:00:00+00:00",
            "dataset_name": "customers.csv",
            "risk_score": 20,
        },
    ])

    result = analyze_mitigation_effectiveness(
        make_actions(),
        history,
    )

    assert result.iloc[0]["before_risk_score"] == 60
    assert result.iloc[0]["after_risk_score"] == 30


def test_empty_actions_returns_empty_result():
    actions = pd.DataFrame(columns=[
        "action_id",
        "dataset_name",
        "status",
        "created_at",
        "updated_at",
    ])

    result = analyze_mitigation_effectiveness(
        actions,
        make_history(),
    )

    assert result.empty
    assert list(result.columns) == EFFECTIVENESS_COLUMNS


def test_rejects_non_dataframe_actions():
    with pytest.raises(TypeError, match="actions"):
        analyze_mitigation_effectiveness(
            [],
            make_history(),
        )


def test_rejects_non_dataframe_history():
    with pytest.raises(TypeError, match="risk_history"):
        analyze_mitigation_effectiveness(
            make_actions(),
            [],
        )


def test_rejects_missing_action_columns():
    actions = pd.DataFrame([
        {"action_id": "action-001"}
    ])

    with pytest.raises(ValueError, match="actions"):
        analyze_mitigation_effectiveness(
            actions,
            make_history(),
        )


def test_rejects_missing_history_columns():
    history = pd.DataFrame([
        {"timestamp": "2026-11-01"}
    ])

    with pytest.raises(ValueError, match="risk_history"):
        analyze_mitigation_effectiveness(
            make_actions(),
            history,
        )


def test_invalid_timestamps_return_insufficient_data():
    actions = make_actions(
        created_at="invalid-date",
    )

    result = analyze_mitigation_effectiveness(
        actions,
        make_history(),
    )

    assert result.iloc[0]["effectiveness"] == "Insufficient Data"


def test_risk_scores_outside_valid_range_are_ignored():
    history = make_history([
        {
            "timestamp": "2026-11-01T09:00:00+00:00",
            "dataset_name": "customers.csv",
            "risk_score": 150,
        },
        {
            "timestamp": "2026-11-04T10:00:00+00:00",
            "dataset_name": "customers.csv",
            "risk_score": 30,
        },
    ])

    result = analyze_mitigation_effectiveness(
        make_actions(),
        history,
    )

    assert result.iloc[0]["effectiveness"] == "Insufficient Data"


def test_does_not_modify_input_dataframes():
    actions = make_actions()
    history = make_history()

    original_actions = actions.copy(deep=True)
    original_history = history.copy(deep=True)

    analyze_mitigation_effectiveness(actions, history)

    pd.testing.assert_frame_equal(actions, original_actions)
    pd.testing.assert_frame_equal(history, original_history)
