import os

import requests
import streamlit as st

API_URL = os.getenv("BACKEND_URL", "http://localhost:8000")

st.set_page_config(page_title="AI SQL Assistant", page_icon="🔎")
st.title("AI-Powered SQL Assistant")
st.caption("Ask a question about the sample sales database.")

try:
    schema_response = requests.get(f"{API_URL}/schema", timeout=10)
    schema_response.raise_for_status()
    with st.expander("Database schema"):
        st.json(schema_response.json()["tables"])
except requests.RequestException as error:
    st.error(f"Could not load the database schema: {error}")

question = st.text_input(
    "Your question",
    placeholder="Which products generated the most revenue?",
)
if st.button("Generate SQL", type="primary", disabled=not question.strip()):
    st.session_state.pop("generated_query", None)
    try:
        response = requests.post(
            f"{API_URL}/query/generate",
            json={"question": question},
            timeout=60,
        )
        response.raise_for_status()
        st.session_state["generated_query"] = response.json()
    except requests.RequestException as error:
        st.error(f"SQL generation failed: {error}")

generated_query = st.session_state.get("generated_query")
if generated_query:
    st.subheader("Review the query")
    sql = st.text_area("SQL", value=generated_query["sql"], height=150)
    st.markdown("**Explanation**")
    st.write(generated_query["explanation"])
    approved = st.checkbox("I reviewed this query and approve running it.")
    if st.button("Execute approved query", disabled=not approved):
        try:
            response = requests.post(
                f"{API_URL}/query/execute",
                json={"sql": sql, "approved": True},
                timeout=30,
            )
            response.raise_for_status()
            result = response.json()
            st.dataframe(result["rows"], use_container_width=True)
            st.caption(
                f"Returned {len(result['rows'])} row(s). "
                f"Results are limited to 500 rows."
            )
        except requests.RequestException as error:
            st.error(f"Query execution failed: {error}")
