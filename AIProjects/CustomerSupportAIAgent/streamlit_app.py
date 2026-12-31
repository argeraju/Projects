import os

import requests
import streamlit as st

API_URL = os.getenv("BACKEND_URL", "http://localhost:8000")

st.set_page_config(page_title="Customer Support Assistant", page_icon="💬")
st.title("Customer Support Assistant")
st.caption("Ask about customers, products, or support tickets.")

if "messages" not in st.session_state:
    st.session_state.messages = []
if "pending_ticket" not in st.session_state:
    st.session_state.pending_ticket = None

for item in st.session_state.messages:
    with st.chat_message(item["role"]):
        st.markdown(item["content"])
        if item.get("tool_results"):
            with st.expander("Tool execution results"):
                st.json(item["tool_results"])

if prompt := st.chat_input("How can I help?"):
    st.session_state.messages.append({"role": "user", "content": prompt})
    try:
        conversation_history = [
            {"role": item["role"], "content": item["content"]}
            for item in st.session_state.messages[:-1]
            if item["role"] in {"user", "assistant"}
        ]
        response = requests.post(
            f"{API_URL}/chat",
            json={
                "message": prompt,
                "pending_ticket": st.session_state.pending_ticket,
                "conversation_history": conversation_history,
            },
            timeout=60,
        )
        response.raise_for_status()
        result = response.json()
        st.session_state.messages.append(
            {
                "role": "assistant",
                "content": result["answer"],
                "tool_results": result["tool_results"],
            }
        )
        st.session_state.pending_ticket = result.get("pending_ticket")
    except requests.RequestException as error:
        st.session_state.messages.append(
            {"role": "assistant", "content": f"Backend request failed: {error}"}
        )
    st.rerun()

pending_ticket = st.session_state.pending_ticket
if pending_ticket:
    st.warning(
        "Confirm ticket creation for "
        f"**{pending_ticket.get('customer_id', '')}**: "
        f"{pending_ticket.get('issue', '')}"
    )
    confirm_col, cancel_col = st.columns(2)
    if confirm_col.button("Confirm ticket", type="primary"):
        try:
            response = requests.post(
                f"{API_URL}/tickets",
                json={**pending_ticket, "confirm": True},
                timeout=30,
            )
            response.raise_for_status()
            ticket = response.json()
            st.session_state.messages.append(
                {
                    "role": "assistant",
                    "content": f"Ticket **{ticket['ticket_id']}** was created.",
                    "tool_results": [{"tool": "create_support_ticket", "result": ticket}],
                }
            )
            st.session_state.pending_ticket = None
            st.rerun()
        except requests.RequestException as error:
            st.error(f"Ticket creation failed: {error}")
    if cancel_col.button("Cancel"):
        st.session_state.pending_ticket = None
        st.rerun()
