import os

import requests
import streamlit as st

API_URL = os.getenv("RAG_API_URL", "http://localhost:8000").rstrip("/")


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

st.set_page_config(page_title="Document RAG Assistant", page_icon="📚")
st.title("Document RAG Assistant")
st.caption("Upload PDF or DOCX documents, then ask questions grounded in their content.")

with st.sidebar:
    st.header("Add documents")
    uploaded_files = st.file_uploader(
        "Choose PDF or DOCX files",
        type=["pdf", "docx"],
        accept_multiple_files=True,
    )
    if st.button("Index documents", disabled=not uploaded_files):
        for uploaded_file in uploaded_files or []:
            try:
                response = requests.post(
                    f"{API_URL}/documents",
                    files={
                        "file": (
                            uploaded_file.name,
                            uploaded_file.getvalue(),
                            uploaded_file.type or "application/octet-stream",
                        )
                    },
                    timeout=180,
                )
                response.raise_for_status()
                result = response.json()
                st.success(
                    f"Indexed {result['filename']} ({result['chunks_indexed']} chunks)."
                )
            except requests.RequestException as error:
                st.error(
                    f"Could not index {uploaded_file.name}: "
                    f"{_request_error_detail(error)}"
                )

if "last_answer" not in st.session_state:
    st.session_state.last_answer = None

question = st.text_input("Ask a question about your documents")
if st.button("Ask", disabled=not question.strip()):
    st.session_state.last_answer = None
    try:
        response = requests.post(
            f"{API_URL}/ask",
            json={"question": question},
            timeout=120,
        )
        response.raise_for_status()
        st.session_state.last_answer = response.json()
    except requests.RequestException as error:
        st.error(f"Question request failed: {_request_error_detail(error)}")

last_answer = st.session_state.last_answer
if last_answer:
    st.markdown(last_answer["answer"])
    if last_answer["sources"]:
        st.subheader("Sources")
        for source in last_answer["sources"]:
            page = f", page {source['page']}" if source["page"] is not None else ""
            st.markdown(f"[{source['reference']}] **{source['document']}**{page}")
    else:
        st.info("No relevant document excerpts were retrieved.")

    with st.expander("Evaluate answer quality"):
        if not last_answer["contexts"]:
            st.info("Evaluation requires at least one retrieved document excerpt.")
        reference = st.text_area(
            "Expected answer (required by RAGAS)",
            key="evaluation_reference",
        )
        if st.button(
            "Run evaluation",
            disabled=not reference.strip() or not last_answer["contexts"],
        ):
            try:
                response = requests.post(
                    f"{API_URL}/evaluate",
                    json={
                        "question": last_answer["question"],
                        "answer": last_answer["answer"],
                        "contexts": last_answer["contexts"],
                        "reference": reference,
                    },
                    timeout=300,
                )
                response.raise_for_status()
                st.json(response.json()["scores"])
            except requests.RequestException as error:
                st.error(f"Evaluation failed: {_request_error_detail(error)}")
