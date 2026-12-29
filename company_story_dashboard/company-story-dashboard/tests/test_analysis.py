
import pandas as pd
import pytest

from services.financial_analysis import analyze_finances


@pytest.fixture
def financial_data():
    return pd.DataFrame([
        {
            "id": "S1001",
            "form": "Accounts",
            "financial_year": "2022-23",
            "revenue_inr": 1000000,
            "profit_inr": 200000,
            "note": ""
        },
        {
            "id": "S1002",
            "form": "Accounts",
            "financial_year": "2023-24",
            "revenue_inr": 1500000,
            "profit_inr": 300000,
            "note": ""
        },
        {
            "id": "S1003",
            "form": "Accounts",
            "financial_year": "2024-25",
            "revenue_inr": 1800000,
            "profit_inr": 270000,
            "note": ""
        }
    ])


def test_financial_year_sorting(financial_data):
    result = analyze_finances(financial_data)
    assert result["financial_year"].tolist() == [
        "2022-23", "2023-24", "2024-25"
    ]


def test_profit_margin(financial_data):
    result = analyze_finances(financial_data)
    assert result.iloc[0]["profit_margin_pct"] == pytest.approx(20)


def test_revenue_growth(financial_data):
    result = analyze_finances(financial_data)
    assert result.iloc[1]["revenue_growth_pct"] == pytest.approx(50)


def test_profit_change_percentage(financial_data):
    result = analyze_finances(financial_data)
    assert result.iloc[1]["profit_change_pct"] == pytest.approx(50)


def test_profit_change_inr(financial_data):
    result = analyze_finances(financial_data)
    assert result.iloc[1]["profit_change_inr"] == 100000


def test_margin_change_percentage_points(financial_data):
    result = analyze_finances(financial_data)
    assert result.iloc[1]["margin_change_pp"] == pytest.approx(0)


def test_first_year_growth_unavailable(financial_data):
    result = analyze_finances(financial_data)
    assert pd.isna(result.iloc[0]["revenue_growth_pct"])


def test_profit_status(financial_data):
    result = analyze_finances(financial_data)
    assert result.iloc[0]["financial_status"] == "Profit"


def test_loss_status(financial_data):
    financial_data.loc[0, "profit_inr"] = -100000
    result = analyze_finances(financial_data)
    assert result.iloc[0]["financial_status"] == "Loss"


def test_break_even_status(financial_data):
    financial_data.loc[0, "profit_inr"] = 0
    result = analyze_finances(financial_data)
    assert result.iloc[0]["financial_status"] == "Break-even"


def test_missing_financial_year_is_inserted(financial_data):
    financial_data = financial_data[
        financial_data["financial_year"] != "2023-24"
    ]
    result = analyze_finances(financial_data)

    assert result["financial_year"].tolist() == [
        "2022-23", "2023-24", "2024-25"
    ]
    assert result.iloc[1]["financial_status"] == "Unavailable"


def test_zero_revenue_produces_nan_margin_and_growth(financial_data):
    financial_data.loc[0, "revenue_inr"] = 0
    result = analyze_finances(financial_data)

    assert pd.isna(result.iloc[0]["profit_margin_pct"])
    assert pd.isna(result.iloc[1]["revenue_growth_pct"])


def test_missing_profit_produces_unavailable_status(financial_data):
    financial_data.loc[1, "profit_inr"] = None
    result = analyze_finances(financial_data)

    assert result.iloc[1]["financial_status"] == "Unavailable"
    assert pd.isna(result.iloc[1]["profit_margin_pct"])
    assert pd.isna(result.iloc[1]["profit_change_inr"])


def test_revenue_increase_anomaly(financial_data):
    result = analyze_finances(financial_data)
    assert result.iloc[1]["revenue_anomaly"] == True


def test_normal_revenue_growth_no_anomaly(financial_data):
    financial_data.loc[1, "revenue_inr"] = 1100000
    result = analyze_finances(financial_data)

    assert result.iloc[1]["revenue_anomaly"] == False


def test_revenue_decline_anomaly(financial_data):
    financial_data.loc[1, "revenue_inr"] = 400000
    result = analyze_finances(financial_data)

    assert result.iloc[1]["revenue_anomaly"] == True


def test_nonfinancial_forms_are_excluded(financial_data):
    extra = pd.DataFrame([{
        "id": "S1004",
        "form": "Director joined",
        "financial_year": "2023-24",
        "revenue_inr": 5000000,
        "profit_inr": 1000000,
        "note": ""
    }])

    data = pd.concat([financial_data, extra], ignore_index=True)
    result = analyze_finances(data)

    assert len(result) == 3
    assert set(result["form"].dropna().str.lower()) == {"accounts"}


def test_revised_accounts_record_is_preferred(financial_data):
    revised = financial_data.iloc[[1]].copy()
    revised["id"] = "S1171"
    revised["note"] = "Revised"
    revised["revenue_inr"] = 2000000

    data = pd.concat([financial_data, revised], ignore_index=True)
    result = analyze_finances(data)

    selected = result[result["financial_year"] == "2023-24"].iloc[0]
    assert selected["revenue_inr"] == 2000000


def test_conflicting_accounts_raise_error(financial_data):
    duplicate = financial_data.iloc[[1]].copy()
    duplicate["id"] = "S9999"

    data = pd.concat([financial_data, duplicate], ignore_index=True)

    with pytest.raises(ValueError, match="Conflicting accounts"):
        analyze_finances(data)


def test_missing_required_columns_raise_error():
    data = pd.DataFrame({
        "form": ["Accounts"],
        "financial_year": ["2023-24"]
    })

    with pytest.raises(ValueError, match="Missing columns"):
        analyze_finances(data)


def test_invalid_financial_year_is_excluded():
    data = pd.DataFrame([{
        "form": "Accounts",
        "financial_year": "2022-25",
        "revenue_inr": 1000000,
        "profit_inr": 200000
    }])

    with pytest.raises(ValueError, match="No valid Accounts"):
        analyze_finances(data)


def test_empty_financial_data_raises_error():
    data = pd.DataFrame(columns=[
        "form", "financial_year", "revenue_inr", "profit_inr"
    ])

    with pytest.raises(ValueError, match="No valid Accounts"):
        analyze_finances(data)


def test_inferred_financial_year_is_excluded(financial_data):
    financial_data["financial_year_inferred"] = True

    with pytest.raises(ValueError, match="No valid Accounts"):
        analyze_finances(financial_data)


def test_previous_negative_profit_percentage_unavailable(financial_data):
    financial_data.loc[0, "profit_inr"] = -100000
    result = analyze_finances(financial_data)

    assert pd.isna(result.iloc[1]["profit_change_pct"])


def test_previous_negative_profit_absolute_change_calculated(financial_data):
    financial_data.loc[0, "profit_inr"] = -100000
    result = analyze_finances(financial_data)

    assert result.iloc[1]["profit_change_inr"] == 400000
