import os

import requests
import streamlit as st

API_URL = os.getenv("CODE_REVIEW_API_URL", "http://localhost:8000").rstrip("/")


def _request_error_detail(error: requests.RequestException) -> str:
    response = error.response
    if response is not None:
        try:
            detail = response.json().get("detail")
        except (AttributeError, ValueError):
            detail = None
        if detail:
            return str(detail)
        if response.text:
            return response.text
    return str(error)

st.set_page_config(page_title="AI Code Review Assistant", page_icon="🔎")
st.title("AI Code Review Assistant")
st.caption(
    "Review Python and C# source for actionable issues. Uploaded code is analyzed "
    "as text and is never executed."
)

uploaded_file = st.file_uploader(
    "Upload a Python (.py) or C# (.cs) source file",
    type=["py", "cs"],
)

if st.button("Review code", disabled=uploaded_file is None):
    st.session_state.pop("code_review", None)
    try:
        response = requests.post(
            f"{API_URL}/review",
            files={
                "file": (
                    uploaded_file.name,
                    uploaded_file.getvalue(),
                    "text/plain",
                )
            },
            timeout=180,
        )
        response.raise_for_status()
        st.session_state["code_review"] = response.json()
    except requests.RequestException as error:
        st.error(f"Code review failed: {_request_error_detail(error)}")

result = st.session_state.get("code_review")
if result:
    report = result["report"]
    st.subheader("Summary")
    st.write(report["summary"])

    st.subheader("Findings")
    if not report["findings"]:
        st.success("No actionable findings were identified.")
    for finding in report["findings"]:
        location = finding["file_name"]
        if finding["line_number"] is not None:
            location += f":{finding['line_number']}"
        with st.container(border=True):
            st.markdown(
                f"**{finding['category'].replace('_', ' ').title()} · "
                f"{finding['severity'].title()} severity · "
                f"{finding['confidence'].title()} confidence**"
            )
            st.caption(location)
            st.write(finding["explanation"])
            st.markdown(f"**Suggested improvement:** {finding['suggested_improvement']}")

    st.subheader("Suggested unit tests")
    if report["suggested_tests"]:
        for test in report["suggested_tests"]:
            st.markdown(f"- {test}")
    else:
        st.info("No additional unit tests were suggested.")

    st.download_button(
        "Download Markdown report",
        data=result["markdown"],
        file_name="code-review.md",
        mime="text/markdown",
    )
