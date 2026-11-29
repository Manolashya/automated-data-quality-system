from pathlib import Path
import pandas as pd


ACTION_REQUIRED_COLUMNS = [
    "action_id",
    "dataset_name",
    "status",
    "created_at",
    "updated_at",
]

HISTORY_REQUIRED_COLUMNS = [
    "timestamp",
    "dataset_name",
    "risk_score",
]

EFFECTIVENESS_COLUMNS = [
    "action_id",
    "dataset_name",
    "status",
    "before_risk_score",
    "after_risk_score",
    "risk_reduction",
    "effectiveness",
    "before_timestamp",
    "after_timestamp",
]


def _validate_dataframe(data, name):
    """Check that the supplied input is a pandas DataFrame."""

    if not isinstance(data, pd.DataFrame):
        raise TypeError(f"{name} must be a pandas DataFrame.")


def _validate_columns(data, required, name):
    """Check that all required columns are available."""

    missing = [
        column for column in required
        if column not in data.columns
    ]

    if missing:
        raise ValueError(
            f"{name} is missing required columns: {missing}"
        )


def analyze_mitigation_effectiveness(
    actions,
    risk_history,
):
    """
    Compare risk scores before and after completed mitigation actions.

    The baseline is the latest risk assessment at or before the
    action creation time. The result is the first assessment at or
    after the action completion time.
    """

    _validate_dataframe(actions, "actions")
    _validate_dataframe(risk_history, "risk_history")

    _validate_columns(
        actions,
        ACTION_REQUIRED_COLUMNS,
        "actions",
    )

    _validate_columns(
        risk_history,
        HISTORY_REQUIRED_COLUMNS,
        "risk_history",
    )

    if actions.empty:
        return pd.DataFrame(columns=EFFECTIVENESS_COLUMNS)

    action_data = actions.copy()
    history_data = risk_history.copy()

    action_data["created_at_parsed"] = pd.to_datetime(
        action_data["created_at"],
        errors="coerce",
        utc=True,
    )

    action_data["updated_at_parsed"] = pd.to_datetime(
        action_data["updated_at"],
        errors="coerce",
        utc=True,
    )

    history_data["timestamp_parsed"] = pd.to_datetime(
        history_data["timestamp"],
        errors="coerce",
        utc=True,
    )

    history_data["risk_score"] = pd.to_numeric(
        history_data["risk_score"],
        errors="coerce",
    )

    history_data["dataset_name"] = (
        history_data["dataset_name"]
        .astype("string")
        .str.strip()
    )

    history_data = history_data.dropna(
        subset=[
            "timestamp_parsed",
            "risk_score",
            "dataset_name",
        ]
    )

    history_data = history_data[
        history_data["risk_score"].between(0, 100)
        & history_data["dataset_name"].ne("")
    ]

    results = []

    for _, action in action_data.iterrows():
        dataset_name = str(action["dataset_name"]).strip()
        status = str(action["status"]).strip()

        result = {
            "action_id": str(action["action_id"]),
            "dataset_name": dataset_name,
            "status": status,
            "before_risk_score": None,
            "after_risk_score": None,
            "risk_reduction": None,
            "effectiveness": "Insufficient Data",
            "before_timestamp": None,
            "after_timestamp": None,
        }

        if status != "Completed":
            result["effectiveness"] = "Not Completed"
            results.append(result)
            continue

        created_at = action["created_at_parsed"]
        completed_at = action["updated_at_parsed"]

        if pd.isna(created_at) or pd.isna(completed_at):
            results.append(result)
            continue

        if completed_at < created_at:
            results.append(result)
            continue

        dataset_history = history_data[
            history_data["dataset_name"] == dataset_name
        ].copy()

        before_records = dataset_history[
            dataset_history["timestamp_parsed"] <= created_at
        ].sort_values("timestamp_parsed")

        after_records = dataset_history[
            dataset_history["timestamp_parsed"] >= completed_at
        ].sort_values("timestamp_parsed")

        if before_records.empty or after_records.empty:
            results.append(result)
            continue

        before_record = before_records.iloc[-1]
        after_record = after_records.iloc[0]

        before_score = float(before_record["risk_score"])
        after_score = float(after_record["risk_score"])

        risk_reduction = round(
            before_score - after_score,
            2,
        )

        if risk_reduction > 0:
            effectiveness = "Improved"
        elif risk_reduction < 0:
            effectiveness = "Worsened"
        else:
            effectiveness = "No Change"

        result.update({
            "before_risk_score": before_score,
            "after_risk_score": after_score,
            "risk_reduction": risk_reduction,
            "effectiveness": effectiveness,
            "before_timestamp": before_record["timestamp"],
            "after_timestamp": after_record["timestamp"],
        })

        results.append(result)

    return pd.DataFrame(
        results,
        columns=EFFECTIVENESS_COLUMNS,
    )
