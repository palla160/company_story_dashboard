import pandas as pd
import pytest

from services.data_cleaner import clean_company_data


# --------------------------------------------------
# 1. Sample Test Data
# --------------------------------------------------

@pytest.fixture
def company_data():
    return {
        "company": "Tarangini Packaging Private Limited",
        "filings": [
            {
                "id": "S1014",
                "form": "Accounts",
                "filed": "2017-10-28",
                "financial_year": "2016-17",
                "unit": "rupees",
                "revenue": 1840000,
                "profit": -310000
            },
            {
                "id": "S1042",
                "form": "Accounts",
                "filed": "2018-10-30",
                "financial_year": "2017-18",
                "unit": "lakhs",
                "revenue": 96.4,
                "profit": 4.1
            }
        ]
    }


# --------------------------------------------------
# 2. Test Company Name
# --------------------------------------------------

def test_company_name(company_data):
    company_name, _, _, _ = clean_company_data(company_data)

    assert company_name == "Tarangini Packaging Private Limited"


# --------------------------------------------------
# 3. Test Duplicate Removal
# --------------------------------------------------

def test_remove_duplicate_filings(company_data):
    company_data["filings"].append(
        company_data["filings"][0].copy()
    )

    _, filings_df, _, report = clean_company_data(company_data)

    assert len(filings_df) == 2
    assert report["duplicates_removed"] == 1


# --------------------------------------------------
# 4. Test Rupees Conversion
# --------------------------------------------------

def test_rupees_conversion(company_data):
    _, _, accounts_df, _ = clean_company_data(company_data)

    row = accounts_df.loc[
        accounts_df["id"] == "S1014"
    ].iloc[0]

    assert row["revenue_inr"] == pytest.approx(1840000)
    assert row["profit_inr"] == pytest.approx(-310000)


# --------------------------------------------------
# 5. Test Lakhs Conversion
# --------------------------------------------------

def test_lakhs_conversion(company_data):
    _, _, accounts_df, _ = clean_company_data(company_data)

    row = accounts_df.loc[
        accounts_df["id"] == "S1042"
    ].iloc[0]

    assert row["revenue_inr"] == pytest.approx(9640000)
    assert row["profit_inr"] == pytest.approx(410000)


# --------------------------------------------------
# 6. Test Crores Conversion
# --------------------------------------------------

def test_crores_conversion(company_data):
    company_data["filings"].append({
        "id": "S1204",
        "form": "Accounts",
        "filed": "2023-10-29",
        "financial_year": "2022-23",
        "unit": "crores",
        "revenue": 6.38,
        "profit": 0.54
    })

    _, _, accounts_df, _ = clean_company_data(company_data)

    row = accounts_df.loc[
        accounts_df["id"] == "S1204"
    ].iloc[0]

    assert row["revenue_inr"] == pytest.approx(63800000)
    assert row["profit_inr"] == pytest.approx(5400000)


# --------------------------------------------------
# 7. Test Date Normalization
# --------------------------------------------------

def test_date_normalization(company_data):
    company_data["filings"][0]["filed"] = "28/10/2017"

    _, filings_df, _, _ = clean_company_data(company_data)

    row = filings_df.loc[
        filings_df["id"] == "S1014"
    ].iloc[0]

    assert pd.Timestamp(row["filed"]) == pd.Timestamp("2017-10-28")


# --------------------------------------------------
# 8. Test Duplicate Dates with Different Formats
# --------------------------------------------------

def test_duplicate_with_different_date_format(company_data):
    duplicate = company_data["filings"][0].copy()

    duplicate["filed"] = "28/10/2017"

    company_data["filings"].append(duplicate)

    _, filings_df, _, report = clean_company_data(company_data)

    assert len(filings_df) == 2
    assert report["duplicates_removed"] == 1


# --------------------------------------------------
# 9. Test Negative Profit
# --------------------------------------------------

def test_preserve_negative_profit(company_data):
    _, _, accounts_df, _ = clean_company_data(company_data)

    row = accounts_df.loc[
        accounts_df["id"] == "S1014"
    ].iloc[0]

    assert row["profit_inr"] == pytest.approx(-310000)
    assert row["profit_inr"] < 0


# --------------------------------------------------
# 10. Test Missing Financial Values
# --------------------------------------------------

def test_missing_profit_is_preserved(company_data):
    company_data["filings"][1]["profit"] = None

    _, _, accounts_df, report = clean_company_data(company_data)

    row = accounts_df.loc[
        accounts_df["id"] == "S1042"
    ].iloc[0]

    assert pd.isna(row["profit_inr"])

    assert any(
        "S1042" in warning
        for warning in report["warnings"]
    )


# --------------------------------------------------
# 11. Test Revised Accounts
# --------------------------------------------------

def test_select_revised_accounts(company_data):
    company_data["filings"].append({
        "id": "S1171",
        "form": "Accounts",
        "filed": "2018-12-15",
        "financial_year": "2017-18",
        "unit": "lakhs",
        "revenue": 100.0,
        "profit": 5.0,
        "note": "Revised"
    })

    _, filings_df, accounts_df, report = (
        clean_company_data(company_data)
    )

    row = accounts_df.loc[
        accounts_df["financial_year"] == "2017-18"
    ].iloc[0]

    assert row["id"] == "S1171"
    assert row["revenue_inr"] == pytest.approx(10000000)

    # Both original and revised filings remain in history
    assert len(filings_df) == 3

    assert any(
        entry.get("selected_id") == "S1171"
        for entry in report["audit_log"]
    )


# --------------------------------------------------
# 12. Test Nonfinancial Filing Types
# --------------------------------------------------

def test_preserve_nonfinancial_filings(company_data):
    company_data["filings"].append({
        "id": "S1131",
        "form": "Director joined",
        "filed": "2020-12-02",
        "financial_year": None,
        "name": "Farah Khan"
    })

    _, filings_df, accounts_df, _ = (
        clean_company_data(company_data)
    )

    assert "Director joined" in filings_df["form"].values

    # Only Accounts should be selected for financial analysis
    assert "Director joined" not in accounts_df["form"].values


# --------------------------------------------------
# 13. Test Unknown Financial Unit
# --------------------------------------------------

def test_unknown_unit_warning(company_data):
    company_data["filings"][0]["unit"] = "unknown"

    _, _, accounts_df, report = clean_company_data(company_data)

    row = accounts_df.loc[
        accounts_df["id"] == "S1014"
    ].iloc[0]

    assert pd.isna(row["revenue_inr"])

    assert any(
        "Unknown financial unit" in warning
        for warning in report["warnings"]
    )


# --------------------------------------------------
# 14. Test Conflicting Accounts
# --------------------------------------------------

def test_conflicting_accounts_warning(company_data):
    company_data["filings"].append({
        "id": "S9999",
        "form": "Accounts",
        "filed": "2018-12-01",
        "financial_year": "2017-18",
        "unit": "lakhs",
        "revenue": 110,
        "profit": 6
    })

    _, _, accounts_df, report = clean_company_data(company_data)

    # Unresolved accounts should be excluded
    assert "2017-18" not in accounts_df["financial_year"].values

    assert any(
        "conflicting accounts" in warning.lower()
        for warning in report["warnings"]
    )


# --------------------------------------------------
# 15. Test Empty Filings
# --------------------------------------------------

def test_empty_filings():
    data = {
        "company": "Test Company",
        "filings": []
    }

    with pytest.raises(ValueError):
        clean_company_data(data)


# --------------------------------------------------
# 16. Test Missing Required Columns
# --------------------------------------------------

def test_missing_required_columns():
    data = {
        "company": "Test Company",
        "filings": [
            {
                "id": "S1001",
                "form": "Accounts"
            }
        ]
    }

    with pytest.raises(ValueError):
        clean_company_data(data)


# --------------------------------------------------
# 17. Test Cleaning Report
# --------------------------------------------------

def test_cleaning_report(company_data):
    _, filings_df, accounts_df, report = (
        clean_company_data(company_data)
    )

    assert report["original_filings"] == 2
    assert report["cleaned_filings"] == 2
    assert report["duplicates_removed"] == 0
    assert report["account_years_selected"] == 2

    assert len(filings_df) == 2
    assert len(accounts_df) == 2