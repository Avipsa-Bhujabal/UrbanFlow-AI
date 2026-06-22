from __future__ import annotations

import os

import requests
import streamlit as st

from src.copilot import CopilotService


API_URL = os.getenv("URBANFLOW_API_URL", "http://localhost:8000")
SUGGESTED_QUESTIONS = [
    "Which zones have the highest demand?",
    "Why is congestion increasing?",
    "Which weather condition affects trip duration most?",
    "What are the top congestion hotspots?",
]

st.set_page_config(page_title="UrbanFlow Copilot", page_icon="U", layout="wide")
st.title("UrbanFlow Copilot")

if "copilot_messages" not in st.session_state:
    st.session_state.copilot_messages = []

configured_provider = os.getenv("URBANFLOW_COPILOT_PROVIDER", "auto").lower()
has_external_key = bool(os.getenv("OPENAI_API_KEY") or os.getenv("GEMINI_API_KEY"))
with st.sidebar:
    st.metric("Copilot Mode", "AI grounded" if has_external_key and configured_provider != "local" else "Local rules")
    st.caption("Answers use generated gold CSV tables.")

question = None
suggestion_columns = st.columns(2)
for index, suggested in enumerate(SUGGESTED_QUESTIONS):
    with suggestion_columns[index % 2]:
        if st.button(suggested, key=f"copilot-suggestion-{index}", use_container_width=True):
            question = suggested

for message in st.session_state.copilot_messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if message.get("provider"):
            sources = ", ".join(message.get("sources", [])) or "No source table"
            st.caption(f"{message['provider']} | {sources}")

typed_question = st.chat_input("Ask about demand, congestion, weather, or hotspots")
if typed_question:
    question = typed_question

if question:
    st.session_state.copilot_messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        with st.spinner("Analyzing gold tables..."):
            try:
                response = requests.post(
                    f"{API_URL}/copilot/ask",
                    json={"question": question, "max_results": 5},
                    timeout=35,
                )
                response.raise_for_status()
                result = response.json()
            except (requests.RequestException, ValueError):
                result = CopilotService().ask(question, max_results=5).to_dict()
        st.markdown(result["answer"])
        sources = ", ".join(result.get("sources", [])) or "No source table"
        st.caption(f"{result['provider']} | {sources}")

    st.session_state.copilot_messages.append(
        {
            "role": "assistant",
            "content": result["answer"],
            "provider": result["provider"],
            "sources": result.get("sources", []),
        }
    )
