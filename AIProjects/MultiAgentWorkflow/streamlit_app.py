import os

import requests
import streamlit as st

API_URL = os.getenv("MULTI_AGENT_API_URL", "http://localhost:8000")

st.set_page_config(page_title="Multi-Agent Document Review", page_icon="🧭")
st.title("Multi-Agent Document Review")
st.caption("Research, summarize, and verify a text document with three LangGraph agents.")

uploaded_file = st.file_uploader("Upload a UTF-8 text document", type=["txt"])
if st.button("Analyze document", disabled=uploaded_file is None):
    st.session_state.pop("analysis_run", None)
    try:
        response = requests.post(
            f"{API_URL}/analyze",
            files={
                "file": (
                    uploaded_file.name,
                    uploaded_file.getvalue(),
                    "text/plain",
                )
            },
            timeout=300,
        )
        response.raise_for_status()
        st.session_state["analysis_run"] = response.json()
    except requests.RequestException as error:
        detail = error.response.text if error.response is not None else str(error)
        st.error(f"Document analysis failed: {detail}")

result = st.session_state.get("analysis_run")
if result:
    research_tab, analysis_tab, review_tab = st.tabs(
        ["1. Research", "2. Analysis", "3. Review"]
    )
    with research_tab:
        st.subheader("Extracted facts")
        for fact in result["research"]["facts"]:
            st.markdown(f"- **{fact['fact']}**")
            st.caption(f"Source: “{fact['evidence']}”")
        if not result["research"]["facts"]:
            st.info("The research agent did not extract any relevant facts.")

    with analysis_tab:
        analysis = result["analysis"]
        st.subheader("Overview")
        st.write(analysis["overview"])
        st.subheader("Themes")
        st.write(analysis["themes"] or ["No themes identified."])
        st.subheader("Key findings")
        for finding in analysis["key_findings"]:
            st.markdown(f"- {finding}")

    with review_tab:
        checks = result["review"]["checks"]
        unsupported = [check for check in checks if not check["is_supported"]]
        if unsupported:
            st.warning(f"{len(unsupported)} summary claim(s) are unsupported.")
        else:
            st.success("All reviewed summary claims are supported by the source.")
        for check in checks:
            with st.container(border=True):
                verdict = "Supported" if check["is_supported"] else "Unsupported"
                st.markdown(f"**{verdict}:** {check['claim']}")
                st.write(check["reason"])
                if check["evidence"]:
                    st.caption(f"Source: “{check['evidence']}”")
