
import pandas as pd
import json

# Conversion factors to Indian rupees
UNIT_MULTIPLIERS = {
    "rupees": 1,
    "lakhs": 100000,
    "crores": 10000000
}


def fill_missing_financial_years(df):
    """Infer missing financial years using April-March convention."""

    df = df.copy()

    if "financial_year" not in df.columns:
        df["financial_year"] = pd.NA

    df["original_financial_year"] = df["financial_year"]
    df["financial_year_inferred"] = False

    for index, row in df.iterrows():

        year = row["financial_year"]
        filed = row["filed"]

        if pd.isna(year) or str(year).strip() == "":

            if pd.notna(filed):

                start_year = (
                    filed.year if filed.month >= 4
                    else filed.year - 1
                )

                end_year = start_year + 1

                inferred_year = (
                    f"{start_year}-{str(end_year)[-2:]}"
                )

                df.at[index, "financial_year"] = inferred_year
                df.at[index, "financial_year_inferred"] = True

    return df


def clean_company_data(company_data):

    company_name = company_data.get(
        "company", "Unknown Company"
    )

    filings = company_data.get("filings", [])

    if not isinstance(filings, list) or not filings:
        raise ValueError("No valid filings found.")

    # Preserve every original filing field
    df = pd.DataFrame(filings).copy()

    required_columns = {
        "id", "form", "filed", "financial_year"
    }

    if not required_columns.issubset(df.columns):
        raise ValueError("Required filing columns are missing.")

    original_count = len(df)

    warnings = []
    audit_log = []

    # 1. Remove unnecessary spaces
    for column in ["id", "form", "unit", "financial_year", "note"]:

        if column in df.columns:

            df[column] = df[column].apply(
                lambda value: value.strip()
                if isinstance(value, str)
                else value
            )

    # 2. Standardize dates
    def parse_filing_date(value):

        if not isinstance(value, str):
            return pd.NaT

        for date_format in ("%Y-%m-%d", "%d/%m/%Y"):

            try:
                return pd.to_datetime(
                    value,
                    format=date_format,
                    errors="raise"
                )

            except (ValueError, TypeError):
                continue

        return pd.NaT

    df["filed"] = df["filed"].apply(parse_filing_date)

    if df["filed"].isna().any():
        warnings.append("Some filings have invalid or missing dates.")

    # 3. Remove exact duplicates after date normalization
    def normalize_for_comparison(value):

        if isinstance(value, (list, dict)):
            return json.dumps(value, sort_keys=True)

        if pd.isna(value):
            return None

        return value

    comparison_df = df.map(normalize_for_comparison)

    duplicate_mask = comparison_df.duplicated(keep="first")

    for _, row in df.loc[duplicate_mask].iterrows():

        audit_log.append({
            "id": row["id"],
            "action": "Duplicate removed"
        })

    df = df.loc[~duplicate_mask].copy()

    duplicates_removed = original_count - len(df)

    # 4. Flag conflicting IDs
    conflicting_ids = df.loc[
        df["id"].duplicated(keep=False), "id"
    ].unique()

    if len(conflicting_ids):

        warnings.append(
            f"Conflicting filing IDs require review: "
            f"{list(conflicting_ids)}"
        )

    # 5. Financial columns
    for column in ["revenue", "profit"]:

        if column not in df.columns:
            df[column] = pd.NA

        df[column] = pd.to_numeric(
            df[column],
            errors="coerce"
        )

    if "unit" not in df.columns:
        df["unit"] = pd.NA

    df["unit"] = df["unit"].apply(
        lambda value: value.lower().strip()
        if isinstance(value, str)
        else value
    )

    # 6. Convert financial values to INR
    df["revenue_inr"] = pd.NA
    df["profit_inr"] = pd.NA

    accounts_mask = df["form"].eq("Accounts")

    for index, row in df.loc[accounts_mask].iterrows():

        multiplier = UNIT_MULTIPLIERS.get(row["unit"])

        if multiplier is None:

            warnings.append(
                f"Unknown financial unit in filing {row['id']}."
            )

            continue

        if pd.notna(row["revenue"]):
            df.at[index, "revenue_inr"] = (
                row["revenue"] * multiplier
            )

        if pd.notna(row["profit"]):
            df.at[index, "profit_inr"] = (
                row["profit"] * multiplier
            )

    df["revenue_inr"] = pd.to_numeric(
        df["revenue_inr"], errors="coerce"
    )

    df["profit_inr"] = pd.to_numeric(
        df["profit_inr"], errors="coerce"
    )

    # 7. Infer missing financial years
    df = fill_missing_financial_years(df)

    inferred_records = df[df["financial_year_inferred"]]

    for _, row in inferred_records.iterrows():

        audit_log.append({
            "id": row["id"],
            "action": "Financial year inferred",
            "inferred_year": row["financial_year"],
            "filing_date": (
                str(row["filed"].date())
                if pd.notna(row["filed"])
                else None
            )
        })

    if len(inferred_records):

        warnings.append(
            f"{len(inferred_records)} financial years were inferred. "
            "Verify these estimated reporting periods."
        )

    # 8. Select accounts for financial summary ONLY
    accounts_mask = df["form"].eq("Accounts")
    accounts = df.loc[accounts_mask].copy()

    missing_financials = accounts[
        ["revenue_inr", "profit_inr"]
    ].isna().any(axis=1)

    for filing_id in accounts.loc[missing_financials, "id"]:

        warnings.append(
            f"Missing or invalid financial values in {filing_id}."
        )

    selected_accounts = []

    valid_year_accounts = accounts.dropna(
        subset=["financial_year"]
    )

    for year, group in valid_year_accounts.groupby(
        "financial_year",
        sort=True
    ):

        if len(group) == 1:

            selected_accounts.append(group.iloc[0])
            continue

        if "note" in group.columns:

            revised = group[
                group["note"]
                .fillna("")
                .str.lower()
                .eq("revised")
            ]

        else:
            revised = group.iloc[0:0]

        if len(revised) == 1:

            selected_accounts.append(revised.iloc[0])

            audit_log.append({
                "financial_year": year,
                "action": "Revised accounts selected",
                "selected_id": revised.iloc[0]["id"],
                "superseded_ids": group.loc[
                    group.index != revised.index[0],
                    "id"
                ].tolist()
            })

            warnings.append(
                f"{year}: revised account selected for summary."
            )

        else:

            warnings.append(
                f"{year}: conflicting accounts require manual review."
            )

    if selected_accounts:

        accounts_data = pd.DataFrame(
            selected_accounts
        ).sort_values("financial_year").reset_index(drop=True)

    else:

        accounts_data = accounts.iloc[0:0].copy()

    # 9. Calculate revenue change in selected financial summary
    accounts_data["revenue_change_pct"] = pd.NA

    for i in range(1, len(accounts_data)):

        previous = accounts_data.iloc[i - 1]
        current = accounts_data.iloc[i]

        previous_revenue = previous["revenue_inr"]
        current_revenue = current["revenue_inr"]

        if (
            pd.notna(previous_revenue)
            and pd.notna(current_revenue)
            and previous_revenue > 0
        ):

            change = (
                (current_revenue - previous_revenue)
                / previous_revenue
            ) * 100

            accounts_data.at[
                i, "revenue_change_pct"
            ] = change

            if abs(change) >= 50:

                warnings.append(
                    f"{current['financial_year']}: revenue changed "
                    f"by {change:.2f}%. Review the figures and units."
                )

    # 10. Sort COMPLETE filing history
    df = df.sort_values(
        "filed",
        na_position="last"
    ).reset_index(drop=True)

    # IMPORTANT:
    # df contains ALL cleaned filing records.
    # accounts_data contains ONLY selected financial accounts.

    cleaning_report = {
        "original_filings": original_count,
        "duplicates_removed": duplicates_removed,
        "cleaned_filings": len(df),
        "accounts_records": len(accounts),
        "account_years_selected": len(accounts_data),
        "financial_years_inferred": len(inferred_records),
        "warnings": warnings,
        "audit_log": audit_log
    }

    return (
        company_name,
        df,
        accounts_data,
        cleaning_report
    )


# -------------------------------
# TEST THE CLEANING FUNCTION
# -------------------------------

if __name__ == "__main__":

    with open("filings.json", "r", encoding="utf-8") as file:
        company_data = json.load(file)

    (
        company_name,
        cleaned_filings,
        accounts_data,
        cleaning_report
    ) = clean_company_data(company_data)

    print("\nCOMPANY:", company_name)

    print("\nCOMPLETE CLEANED FILING HISTORY:")
    print(cleaned_filings.to_string(index=False))

    print("\nTOTAL CLEANED FILINGS:", len(cleaned_filings))

    print("\nSELECTED FINANCIAL ACCOUNTS:")
    print(accounts_data.to_string(index=False))

    print("\nTOTAL SELECTED ACCOUNT YEARS:", len(accounts_data))

    print("\nCLEANING REPORT:")
    print(json.dumps(cleaning_report, indent=4, default=str))

    print("\nVERIFY ORIGINAL FIELDS:")
    print(
        cleaned_filings[
            cleaned_filings["id"] == "S1001"
        ].to_dict(orient="records")
    )
