
import re
import numpy as np
import pandas as pd


REQUIRED_COLUMNS = {
    "form",
    "financial_year",
    "revenue_inr",
    "profit_inr",
}

ANOMALY_THRESHOLD = 50.0


def _validate_columns(df):
    missing = REQUIRED_COLUMNS - set(df.columns)

    if missing:
        raise ValueError(
            f"Missing columns: {', '.join(sorted(missing))}"
        )


def _parse_financial_year(value):
    if pd.isna(value):
        return None

    match = re.fullmatch(
        r"(\d{4})-(\d{2})",
        str(value).strip()
    )

    if not match:
        return None

    start_year = int(match.group(1))
    end_year = int(match.group(2))

    if end_year != (start_year + 1) % 100:
        return None

    return start_year


def _select_accounts_records(df):
    selected = []

    for year, group in df.groupby(
        "financial_year",
        sort=False
    ):

        if len(group) == 1:
            selected.append(group.iloc[0])
            continue

        if "note" in group.columns:
            revised_mask = (
                group["note"]
                .fillna("")
                .astype(str)
                .str.strip()
                .str.lower()
                .eq("revised")
            )
        else:
            revised_mask = pd.Series(
                False,
                index=group.index
            )

        revised = group[revised_mask]

        if len(revised) == 1:
            selected.append(revised.iloc[0])

        elif len(revised) > 1:
            raise ValueError(
                f"Conflicting accounts for {year}: "
                "multiple Revised records found."
            )

        else:
            raise ValueError(
                f"Conflicting accounts for {year}: "
                "multiple non-revised records found."
            )

    if not selected:
        raise ValueError("No valid Accounts records found.")

    return pd.DataFrame(selected).reset_index(drop=True)


def _calculate_metrics(df):
    df = df.copy()

    df["revenue_inr"] = pd.to_numeric(
        df["revenue_inr"],
        errors="coerce"
    )

    df["profit_inr"] = pd.to_numeric(
        df["profit_inr"],
        errors="coerce"
    )

    # Profit margin
    df["profit_margin_pct"] = (
        df["profit_inr"] / df["revenue_inr"] * 100
    )

    invalid_margin = (
        df["revenue_inr"].isna()
        | df["profit_inr"].isna()
        | df["revenue_inr"].eq(0)
    )

    df.loc[
        invalid_margin,
        "profit_margin_pct"
    ] = np.nan

    # Initialize change metrics
    df["revenue_growth_pct"] = np.nan
    df["profit_change_pct"] = np.nan
    df["profit_change_inr"] = np.nan
    df["margin_change_pp"] = np.nan

    for i in range(1, len(df)):

        previous = df.iloc[i - 1]
        current = df.iloc[i]

        if (
            previous["financial_status"] == "Unavailable"
            or current["financial_status"] == "Unavailable"
        ):
            continue

        previous_revenue = previous["revenue_inr"]
        current_revenue = current["revenue_inr"]

        previous_profit = previous["profit_inr"]
        current_profit = current["profit_inr"]

        previous_margin = previous["profit_margin_pct"]
        current_margin = current["profit_margin_pct"]

        # Revenue growth
        if (
            pd.notna(previous_revenue)
            and previous_revenue > 0
            and pd.notna(current_revenue)
        ):
            df.loc[df.index[i], "revenue_growth_pct"] = (
                (current_revenue - previous_revenue)
                / previous_revenue * 100
            )

        # Absolute profit change
        if (
            pd.notna(previous_profit)
            and pd.notna(current_profit)
        ):
            df.loc[df.index[i], "profit_change_inr"] = (
                current_profit - previous_profit
            )

            # Percentage change only if previous profit is positive
            if previous_profit > 0:
                df.loc[df.index[i], "profit_change_pct"] = (
                    (current_profit - previous_profit)
                    / previous_profit * 100
                )

        # Profit margin change in percentage points
        if (
            pd.notna(previous_margin)
            and pd.notna(current_margin)
        ):
            df.loc[df.index[i], "margin_change_pp"] = (
                current_margin - previous_margin
            )

    return df


def analyze_finances(cleaned_df):
    """
    Analyse Accounts filings only.

    Returns one record per valid financial year.
    Missing years are included with Unavailable status.

    The original complete filing history is preserved
    separately in filings_df by data_cleaner.py.
    """

    if not isinstance(cleaned_df, pd.DataFrame):
        raise ValueError(
            "Input must be a pandas DataFrame."
        )

    # 1. Validate columns
    _validate_columns(cleaned_df)

    # 2. Select Accounts filings only
    df = cleaned_df[
        cleaned_df["form"]
        .fillna("")
        .astype(str)
        .str.strip()
        .str.lower()
        .eq("accounts")
    ].copy()

    if df.empty:
        raise ValueError(
            "No valid Accounts records found."
        )

    # 3. Exclude inferred financial years
    if "financial_year_inferred" in df.columns:
        inferred = (
            df["financial_year_inferred"]
            .fillna(False)
            .astype(bool)
        )

        df = df[~inferred].copy()

    if df.empty:
        raise ValueError(
            "No valid Accounts records found."
        )

    # 4. Validate financial years
    df["start_year"] = df["financial_year"].apply(
        _parse_financial_year
    )

    df = df[df["start_year"].notna()].copy()

    if df.empty:
        raise ValueError(
            "No valid Accounts records found."
        )

    df["start_year"] = df["start_year"].astype(int)

    # Standardize financial-year labels
    df["financial_year"] = df["start_year"].apply(
        lambda year: (
            f"{year}-{(year + 1) % 100:02d}"
        )
    )

    # 5. Select one Accounts filing per year
    df = _select_accounts_records(df)

    df["start_year"] = df["start_year"].astype(int)

    df = df.sort_values(
        "start_year"
    ).reset_index(drop=True)

    # 6. Build continuous financial-year timeline
    first_year = int(df["start_year"].min())
    last_year = int(df["start_year"].max())

    timeline = pd.DataFrame({
        "start_year": range(
            first_year,
            last_year + 1
        )
    })

    timeline["financial_year"] = timeline[
        "start_year"
    ].apply(
        lambda year: (
            f"{year}-{(year + 1) % 100:02d}"
        )
    )

    results = timeline.merge(
        df,
        on=["start_year", "financial_year"],
        how="left"
    )

    # 7. Determine financial status
    results["financial_status"] = "Unavailable"

    valid = (
        results["revenue_inr"].notna()
        & results["profit_inr"].notna()
    )

    results.loc[
        valid & (results["profit_inr"] > 0),
        "financial_status"
    ] = "Profit"

    results.loc[
        valid & (results["profit_inr"] < 0),
        "financial_status"
    ] = "Loss"

    results.loc[
        valid & (results["profit_inr"] == 0),
        "financial_status"
    ] = "Break-even"

    # 8. Calculate metrics
    results = _calculate_metrics(results)

    # 9. Detect unusual revenue changes
    results["revenue_anomaly"] = (
        results["revenue_growth_pct"]
        .abs()
        .ge(ANOMALY_THRESHOLD)
        .fillna(False)
    )

    # 10. Return chronological financial results
    return results.sort_values(
        "start_year"
    ).reset_index(drop=True)
