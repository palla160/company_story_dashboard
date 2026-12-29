
import json
import streamlit as st


def upload_json():

    uploaded_file = st.file_uploader(
        "Upload company filing data",
        type=["json"]
    )

    if uploaded_file is None:
        return None

    try:
        company_data = json.load(uploaded_file)

        if not isinstance(company_data, dict):
            st.error("Expected a JSON object containing company and filings.")
            return None

        if not company_data:
            st.warning("The uploaded JSON file is empty.")
            return None

        if not isinstance(company_data.get("filings"), list):
            st.error("The JSON must contain a filings list.")
            return None

        st.success("JSON file uploaded successfully!")

        return company_data

    except json.JSONDecodeError:
        st.error("Invalid JSON file.")
        return None

    except Exception as error:
        st.error(f"Unable to process file: {error}")
        return None
