import streamlit as st
from backend.agent.agent import ask

st.set_page_config(
    page_title="VIT Timetable Assistant",
    page_icon="🎓",
    layout="centered"
)

# ── Styling ──────────────────────────────────────────────────────────────────
st.markdown("""
<style>
    .main { background-color: #f8f9fa; }
    .stChatMessage { border-radius: 12px; }
    .title-block { text-align: center; padding: 1rem 0 0.5rem; }
    .subtitle { text-align: center; color: #6c757d; font-size: 0.95rem; margin-bottom: 1.5rem; }
    .suggestion-btn { margin: 0.2rem; }
</style>
""", unsafe_allow_html=True)

# ── Header ───────────────────────────────────────────────────────────────────
st.markdown('<div class="title-block"><h2>🎓 VIT Timetable AI Assistant</h2></div>', unsafe_allow_html=True)
st.markdown('<div class="subtitle">Computer Engineering Department </div>', unsafe_allow_html=True)

# ── Session state ─────────────────────────────────────────────────────────────
if "messages" not in st.session_state:
    st.session_state.messages = []

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.header("ℹ️ About")
    st.markdown("""
    Ask me anything about the **TY Computer Engineering** timetable:
    - 📅 Faculty schedules
    - 🏫 Room availability
    - 👨‍🏫 Who teaches what
    - ⏰ Free slots
    - 📊 Faculty workload
    """)
    st.page_link("pages/generate_timetable.py", label="🛠️ Generate New Timetable")
    st.divider()
    st.divider()
    st.subheader("💡 Sample Questions")
    suggestions = [
        "Where is SRS right now?",
        "Show TY-A timetable for Monday",
        "Is AMM free on Tuesday at 10?",
        "Which rooms are free on Wednesday at 2pm?",
        "Show RVK's full timetable",
        "Who teaches AI?",
        "Free faculty on Monday at 11?",
        "What is AMM's workload?",
        "Free slots for SAP on Thursday",
    ]
    for s in suggestions:
        if st.button(s, key=f"btn_{s}", use_container_width=True):
            st.session_state.pending_query = s

    st.divider()
    if st.button("🗑️ Clear Chat", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

# ── Chat history ──────────────────────────────────────────────────────────────
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# ── Handle sidebar button click ───────────────────────────────────────────────
if "pending_query" in st.session_state:
    query = st.session_state.pop("pending_query")
    st.session_state.messages.append({"role": "user", "content": query})
    with st.chat_message("user"):
        st.markdown(query)
    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            response = ask(query, st.session_state.messages[:-1])
        st.markdown(f"```\n{response}\n```" if "\n" in response else response)
    st.session_state.messages.append({"role": "assistant", "content": response})
    st.rerun()

# ── Chat input ────────────────────────────────────────────────────────────────
if prompt := st.chat_input("Ask about timetable, faculty, rooms..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)
    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            response = ask(prompt, st.session_state.messages[:-1])
        # format tabular responses nicely
        if "\n" in response and len(response) > 100:
            st.code(response, language="")
        else:
            st.markdown(response)
    st.session_state.messages.append({"role": "assistant", "content": response})
