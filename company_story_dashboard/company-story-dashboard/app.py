import json
import streamlit as st

from services.data_cleaner import clean_company_data
from services.financial_analysis import analyze_finances
from services.insight_generator import generate_insights
from components.dashboard import render_dashboard


st.set_page_config(
    page_title="Company Story Dashboard",
    page_icon="📊",
    layout="wide"
)

st.title("📊 Company Story Dashboard")

st.write(
    "Upload company filing data to explore "
    "financial performance and company history."
)

uploaded_file = st.file_uploader(
    "Upload Company Filing JSON",
    type=["json"]
)

if uploaded_file is None:

    st.info("Upload a JSON file to begin.")

    st.stop()


try:

    # 1. Read JSON

    company_data = json.load(uploaded_file)

    # 2. Clean company data

    company_name, filings_df, accounts_df, report = (
        clean_company_data(company_data)
    )

    # 3. Financial analysis

    financial_results = analyze_finances(
        filings_df
    )

    # 4. Generate insights

    insights = generate_insights(
        company_name,
        filings_df,
        financial_results
    )

    # 5. Display dashboard

    render_dashboard(
        company_name,
        filings_df,
        financial_results,
        insights,
        report
    )

except json.JSONDecodeError:

    st.error("Invalid JSON file.")

except (ValueError, TypeError, KeyError) as error:

    st.error(f"Unable to process company data: {error}")

except Exception as error:

    st.error("An unexpected error occurred.")

    with st.expander("Technical Error Details"):

        st.exception(error)