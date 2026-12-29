
import pandas as pd


def format_inr_lakh(value):
    if pd.isna(value):
        return "Unavailable"
    return f"₹{value / 100000:,.2f} lakh"


def prepare_financial_data(financial_results):
    """Normalize financial columns before generating insights."""

    df = financial_results.copy()

    required_defaults = {
        "financial_year": "Unknown",
        "revenue_inr": pd.NA,
        "profit_inr": pd.NA,
        "profit_margin_pct": pd.NA,
        "revenue_growth_pct": pd.NA,
    }

    for column, default in required_defaults.items():
        if column not in df.columns:
            df[column] = default

    # Create start_year if financial_analysis.py did not provide it.
    if "start_year" not in df.columns:
        df["start_year"] = pd.to_numeric(
            df["financial_year"]
            .astype(str)
            .str.extract(r"(\d{4})")[0],
            errors="coerce"
        )

    return df.sort_values(
        "start_year",
        na_position="last"
    )


def get_filing_date_column(df):
    for column in ["filed", "filing_date", "date", "filed_date"]:
        if column in df.columns:
            return column
    return None


def generate_financial_insights(financial_results):

    insights = []
    df = prepare_financial_data(financial_results)

    for _, row in df.iterrows():

        year = row["financial_year"]
        revenue = row["revenue_inr"]
        profit = row["profit_inr"]
        margin = row["profit_margin_pct"]
        growth = row["revenue_growth_pct"]

        if pd.isna(revenue) and pd.isna(profit):
            insights.append(
                f"{year}: Financial figures are unavailable."
            )
            continue

        message = (
            f"{year}: Revenue was {format_inr_lakh(revenue)} "
            f"and profit was {format_inr_lakh(profit)}."
        )

        if pd.notna(margin):
            message += f" Profit margin was {margin:.2f}%."

        if pd.notna(growth):
            if growth > 0:
                message += f" Revenue grew by {growth:.2f}%."
            elif growth < 0:
                message += f" Revenue fell by {abs(growth):.2f}%."
            else:
                message += " Revenue remained unchanged."

        insights.append(message)

    return insights


def generate_company_events(filings_df):

    events = []
    df = filings_df.copy()

    date_column = get_filing_date_column(df)

    if date_column:
        df["_event_date"] = pd.to_datetime(
            df[date_column], errors="coerce"
        )
        df = df.sort_values(
            "_event_date", na_position="last"
        )
    else:
        df["_event_date"] = pd.NaT

    for _, row in df.iterrows():

        form = str(row.get("form", "")).strip().lower()

        filed = row["_event_date"]
        date = (
            filed.strftime("%Y-%m-%d")
            if pd.notna(filed)
            else "Unknown date"
        )

        description = None

        if form == "incorporation":

            description = "The company was incorporated."
            capital = row.get("capital_inr")

            if pd.notna(capital):
                description += (
                    f" Initial capital was ₹{capital:,.0f}."
                )

        elif form == "accounts":

            year = row.get("financial_year", "Unknown")

            if str(row.get("note", "")).strip().lower() == "revised":
                description = (
                    f"Revised financial accounts were filed for {year}."
                )
            else:
                description = (
                    f"Financial accounts were filed for {year}."
                )

        elif form == "annual return":

            shareholders = row.get("shareholders")
            year = row.get("financial_year", "Unknown")

            description = f"Annual return filed for {year}."

            if pd.notna(shareholders):
                description += (
                    f" The company reported "
                    f"{shareholders:,.0f} shareholders."
                )

        elif form == "share allotment":

            description = "The company filed a share allotment."

            shares = row.get("shares")
            raised = row.get("raised_inr")

            if pd.notna(shares):
                description += f" {shares:,.0f} shares were allotted."

            if pd.notna(raised):
                description += f" Capital raised was ₹{raised:,.0f}."

        elif form in ["loan registered", "loan repaid"]:

            lender = row.get("lender")
            amount = row.get("amount_inr")

            description = (
                "A loan was registered."
                if form == "loan registered"
                else "A loan repayment was filed."
            )

            if pd.notna(lender):
                description += f" Lender: {lender}."

            if pd.notna(amount):
                description += f" Amount: ₹{amount:,.0f}."

        elif form in ["director joined", "director left"]:

            name = row.get("director_name")

            if pd.isna(name):
                name = row.get("name")

            if pd.isna(name):
                name = "A director"

            action = (
                "joined the company"
                if form == "director joined"
                else "left the company"
            )

            description = f"{name} {action}."

        else:

            description = (
                f"A filing of type {row.get('form', 'Unknown')} "
                "was recorded."
            )

        events.append({
            "date": date,
            "form": row.get("form"),
            "id": row.get("id"),
            "description": description
        })

    return events


def detect_risks(filings_df, financial_results):

    risks = []
    df = prepare_financial_data(financial_results)

    previous_margin = None

    for _, row in df.iterrows():

        year = row["financial_year"]
        revenue = row["revenue_inr"]
        profit = row["profit_inr"]
        margin = row["profit_margin_pct"]
        growth = row["revenue_growth_pct"]

        if pd.isna(revenue) and pd.isna(profit):

            risks.append({
                "type": "Missing accounts",
                "severity": "Data quality",
                "year": year,
                "message": (
                    f"No usable financial figures are available "
                    f"for {year}."
                )
            })

        if pd.notna(profit) and profit < 0:

            risks.append({
                "type": "Financial loss",
                "severity": "High",
                "year": year,
                "message": (
                    f"The company reported a loss of "
                    f"{format_inr_lakh(abs(profit))} in {year}."
                )
            })

        if pd.notna(growth) and abs(growth) >= 50:

            direction = "increased" if growth > 0 else "decreased"

            risks.append({
                "type": "Revenue anomaly",
                "severity": "Review",
                "year": year,
                "message": (
                    f"Revenue {direction} by {abs(growth):.2f}% "
                    f"in {year}. Verify the figures and units."
                )
            })

        if (
            pd.notna(margin)
            and previous_margin is not None
            and margin < previous_margin
        ):

            risks.append({
                "type": "Falling profit margin",
                "severity": "Medium",
                "year": year,
                "message": (
                    f"Profit margin fell by "
                    f"{previous_margin - margin:.2f} "
                    f"percentage points in {year}."
                )
            })

        if pd.notna(margin):
            previous_margin = margin

    # Loan chronology check
    loans = filings_df.copy()
    date_column = get_filing_date_column(loans)

    if date_column and "form" in loans.columns:
        loans["_event_date"] = pd.to_datetime(
            loans[date_column], errors="coerce"
        )

        registered = loans[
            loans["form"].astype(str).str.lower().str.strip()
            .eq("loan registered")
        ]

        repaid = loans[
            loans["form"].astype(str).str.lower().str.strip()
            .eq("loan repaid")
        ]

        for _, repayment in repaid.iterrows():

            lender = repayment.get("lender")
            amount = repayment.get("amount_inr")
            date = repayment["_event_date"]

            if pd.isna(lender) or pd.isna(amount) or pd.isna(date):
                continue

            matching = registered[
                registered["lender"].eq(lender)
                & pd.to_numeric(
                    registered["amount_inr"], errors="coerce"
                ).eq(amount)
            ]

            if (
                not matching.empty
                and matching["_event_date"].notna().any()
                and date < matching["_event_date"].min()
            ):

                risks.append({
                    "type": "Loan chronology",
                    "severity": "Review",
                    "year": "N/A",
                    "message": (
                        f"A repayment to {lender} was filed before "
                        "a matching loan registration. Verify the "
                        "filings."
                    )
                })

    return risks


def generate_company_story(company_name, financial_results):

    df = prepare_financial_data(financial_results)

    valid = df.dropna(subset=["revenue_inr"])

    if valid.empty:
        return (
            f"Financial information for {company_name} "
            "is currently unavailable."
        )

    first = valid.iloc[0]
    latest = valid.iloc[-1]

    story = (
        f"{company_name} reported revenue of "
        f"{format_inr_lakh(first['revenue_inr'])} "
        f"in {first['financial_year']}."
    )

    if len(valid) > 1:
        story += (
            f" By {latest['financial_year']}, revenue was "
            f"{format_inr_lakh(latest['revenue_inr'])}."
        )

    profit = latest["profit_inr"]
    margin = latest["profit_margin_pct"]

    if pd.notna(profit):
        if profit < 0:
            story += (
                f" The company reported a loss of "
                f"{format_inr_lakh(abs(profit))} "
                f"in that year."
            )
        else:
            story += (
                f" Reported profit was "
                f"{format_inr_lakh(profit)}."
            )

    if pd.notna(margin):
        story += f" Its profit margin was {margin:.2f}%."

    if (
        "revenue_anomaly" in df.columns
        and df["revenue_anomaly"].fillna(False).any()
    ):
        story += (
            " Some annual revenue changes were unusually large "
            "and should be verified against the filings."
        )

    return story


def generate_insights(company_name, filings_df, financial_results):

    return {
        "company_story": generate_company_story(
            company_name, financial_results
        ),
        "financial_insights": generate_financial_insights(
            financial_results
        ),
        "company_events": generate_company_events(
            filings_df
        ),
        "risks": detect_risks(
            filings_df, financial_results
        )
    }
