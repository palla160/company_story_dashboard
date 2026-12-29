
import pandas as pd
import plotly.express as px
import streamlit as st


# --------------------------------------------------
# 1. Prepare Financial Data
# --------------------------------------------------

def prepare_dashboard_data(financial_results):

    df = financial_results.copy()

    required_columns = {
        "financial_year": "Unknown",
        "revenue_inr": pd.NA,
        "profit_inr": pd.NA,
        "profit_margin_pct": pd.NA,
        "revenue_growth_pct": pd.NA,
        "profit_change_pct": pd.NA,
        "financial_status": "Unknown"
    }

    for column, default in required_columns.items():
        if column not in df.columns:
            df[column] = default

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
    ).reset_index(drop=True)


# --------------------------------------------------
# 2. Number Formatting
# --------------------------------------------------

def format_lakh(value):

    if pd.isna(value):
        return "Unavailable"

    return f"₹{value / 100000:,.2f} L"


def format_percent(value):

    if pd.isna(value):
        return "Unavailable"

    return f"{value:,.2f}%"


# --------------------------------------------------
# 3. Company Overview
# --------------------------------------------------

def show_overview(company_name, filings_df, financial_results):

    st.header(company_name)

    if not financial_results.empty:

        valid_years = financial_results.dropna(
            subset=["revenue_inr", "profit_inr"],
            how="all"
        )

        if not valid_years.empty:

            st.caption(
                f"Financial reporting period · "
                f"{valid_years.iloc[0]['financial_year']} to "
                f"{valid_years.iloc[-1]['financial_year']}"
            )

    st.caption(
        f"{len(filings_df)} filings · "
        f"{filings_df['form'].nunique()} filing types"
    )

    if financial_results.empty:
        st.info("No financial results available.")
        return

    latest = financial_results.iloc[-1]

    st.subheader(
        f"Financial Snapshot · {latest['financial_year']}"
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Revenue",
        format_lakh(latest["revenue_inr"])
    )

    col2.metric(
        "Profit / Loss",
        format_lakh(latest["profit_inr"])
    )

    col3.metric(
        "Profit Margin",
        format_percent(latest["profit_margin_pct"])
    )

    col4.metric(
        "Revenue Growth",
        format_percent(latest["revenue_growth_pct"])
    )

    if (
        pd.notna(latest["revenue_growth_pct"])
        and abs(latest["revenue_growth_pct"]) >= 50
    ):
        st.warning(
            "The latest annual revenue change is unusually large. "
            "Verify the reported figures and units."
        )


# --------------------------------------------------
# 4. Company Story
# --------------------------------------------------

def show_company_story(insights):

    st.subheader("📖 Company Story")

    st.info(insights["company_story"])


# --------------------------------------------------
# 5. Financial Charts
# --------------------------------------------------

def show_financial_charts(financial_results):

    st.subheader("📈 Financial Trends")

    chart_df = financial_results.copy()

    chart_df["Revenue (₹ lakh)"] = (
        chart_df["revenue_inr"] / 100000
    )

    chart_df["Profit (₹ lakh)"] = (
        chart_df["profit_inr"] / 100000
    )

    revenue_tab, growth_tab, margin_tab = st.tabs(
        ["Revenue & Profit", "Revenue Growth", "Profit Margin"]
    )

    with revenue_tab:

        fig = px.line(
            chart_df,
            x="financial_year",
            y=["Revenue (₹ lakh)", "Profit (₹ lakh)"],
            markers=True,
            title="Revenue and Profit by Financial Year"
        )

        fig.update_traces(connectgaps=False)

        st.plotly_chart(fig, use_container_width=True)

    with growth_tab:

        fig = px.bar(
            chart_df,
            x="financial_year",
            y="revenue_growth_pct",
            title="Year-over-Year Revenue Growth"
        )

        st.plotly_chart(fig, use_container_width=True)

    with margin_tab:

        fig = px.bar(
            chart_df,
            x="financial_year",
            y="profit_margin_pct",
            title="Profit Margin by Financial Year"
        )

        st.plotly_chart(fig, use_container_width=True)


# --------------------------------------------------
# 6. Financial Table
# --------------------------------------------------

def show_financial_table(financial_results):

    with st.expander("View Financial Performance Table"):

        columns = [
            "financial_year",
            "revenue_inr",
            "profit_inr",
            "profit_margin_pct",
            "revenue_growth_pct",
            "profit_change_pct",
            "financial_status"
        ]

        st.dataframe(
            financial_results[columns],
            use_container_width=True,
            hide_index=True
        )


# --------------------------------------------------
# 7. Financial Insights
# --------------------------------------------------

def show_financial_insights(insights):

    with st.expander("Year-by-Year Financial Insights"):

        for insight in insights["financial_insights"]:
            st.write(f"• {insight}")


# --------------------------------------------------
# 8. Risk Alerts
# --------------------------------------------------

def show_risk_alerts(insights):

    st.subheader("⚠️ Risk Alerts")

    risks = insights["risks"]

    if not risks:
        st.success("No risks detected by the current rules.")
        return

    high_risks = [
        risk for risk in risks
        if risk["severity"] == "High"
    ]

    other_risks = [
        risk for risk in risks
        if risk["severity"] != "High"
    ]

    col1, col2, col3 = st.columns(3)

    col1.metric("Total Alerts", len(risks))
    col2.metric("High Severity", len(high_risks))
    col3.metric("Other Alerts", len(other_risks))

    for risk in high_risks:
        st.error(f"**{risk['type']}**\n\n{risk['message']}")

    with st.expander(f"Review Other Alerts ({len(other_risks)})"):

        for risk in other_risks:
            st.warning(f"**{risk['type']}**\n\n{risk['message']}")


# --------------------------------------------------
# 9. Company Timeline
# --------------------------------------------------

def show_timeline(insights):

    st.subheader("📅 Company Filing Timeline")

    events = insights["company_events"]

    if not events:
        st.info("No filing events available.")
        return

    for event in events:

        with st.expander(
            f"{event['date']} — {event['form']}"
        ):

            st.write(event["description"])

            st.caption(f"Filing ID · {event['id']}")


# --------------------------------------------------
# 10. Filing Explorer
# --------------------------------------------------

def show_filing_explorer(filings_df):

    st.subheader("📂 Filing Explorer")

    form_types = sorted(
        filings_df["form"].dropna().unique().tolist()
    )

    selected_form = st.selectbox(
        "Select Filing Type",
        ["All Forms"] + form_types,
        key="dashboard_form_filter"
    )

    if selected_form == "All Forms":
        filtered_df = filings_df
    else:
        filtered_df = filings_df[
            filings_df["form"] == selected_form
        ]

    st.caption(f"Showing {len(filtered_df)} filings")

    st.dataframe(
        filtered_df,
        use_container_width=True,
        hide_index=True
    )


# --------------------------------------------------
# 11. Data Quality
# --------------------------------------------------

def show_data_quality(report):

    st.subheader("🧹 Data Quality Report")

    col1, col2, col3 = st.columns(3)

    col1.metric("Original Filings", report.get("original_filings", 0))
    col2.metric("Cleaned Filings", report.get("cleaned_filings", 0))
    col3.metric("Duplicates Removed", report.get("duplicates_removed", 0))

    warnings = report.get("warnings", [])

    with st.expander(f"Cleaning Warnings ({len(warnings)})"):

        if warnings:
            for warning in warnings:
                st.warning(warning)
        else:
            st.success("No cleaning warnings.")

    with st.expander("Cleaning Audit Log"):

        audit_log = report.get("audit_log", [])

        if audit_log:
            st.json(audit_log)
        else:
            st.info("No audit entries available.")


# --------------------------------------------------
# 12. Downloads
# --------------------------------------------------

def show_downloads(filings_df, financial_results):

    st.subheader("⬇️ Download Reports")

    col1, col2 = st.columns(2)

    with col1:

        st.download_button(
            "Download Cleaned Filings",
            filings_df.to_csv(index=False).encode("utf-8-sig"),
            "cleaned_filings.csv",
            "text/csv"
        )

    with col2:

        st.download_button(
            "Download Financial Analysis",
            financial_results.to_csv(index=False).encode("utf-8-sig"),
            "financial_analysis.csv",
            "text/csv"
        )


# --------------------------------------------------
# 13. Main Dashboard
# --------------------------------------------------

def render_dashboard(
    company_name,
    filings_df,
    financial_results,
    insights,
    report
):

    financial_results = prepare_dashboard_data(
        financial_results
    )

    show_overview(company_name, filings_df, financial_results)

    st.divider()
    show_company_story(insights)

    st.divider()
    show_financial_charts(financial_results)

    show_financial_table(financial_results)
    show_financial_insights(insights)

    st.divider()
    show_risk_alerts(insights)

    st.divider()
    show_timeline(insights)

    st.divider()
    show_filing_explorer(filings_df)

    st.divider()
    show_data_quality(report)

    st.divider()
    show_downloads(filings_df, financial_results)
