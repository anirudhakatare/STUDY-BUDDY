import requests
import streamlit as st

API = "http://127.0.0.1:8000"

st.set_page_config(page_title="Study Buddy", page_icon="📚", layout="centered")

st.markdown("""
<style>
.banner {background: linear-gradient(120deg, #4361ee, #8338ec, #e63946);
         padding: 1.6rem; border-radius: 18px; text-align: center; margin-bottom: 1rem;}
.banner h1 {color: white; margin: 0; padding: 0;}
.banner p {color: #f1f1ff; margin: .4rem 0 0;}
.stButton button {border-radius: 12px; width: 100%;}
[data-testid="stChatMessage"] {border: 1px solid rgba(128,128,128,.25); border-radius: 14px;}
</style>
<div class="banner"><h1>📚 Study Buddy</h1>
<p>Upload your notes, ask questions and test yourself</p></div>
""", unsafe_allow_html=True)


def call(method, path, **kwargs):
    """Send a request to the FastAPI server and return (data, error)."""
    try:
        response = requests.request(method, API + path, timeout=300, **kwargs)
        data = response.json()
    except requests.ConnectionError:
        return None, "Can't reach the server. Is uvicorn running?"
    except (requests.RequestException, ValueError):
        return None, "The server didn't send a proper reply. Check its window."
    if not response.ok:
        return None, str(data.get("detail", data))
    return data, None


state = st.session_state
state.setdefault("messages", [])  # each item: (role, text, sources)

with st.sidebar:
    st.header("📄 Your notes")
    file = st.file_uploader("Choose a PDF", type="pdf")
    if file and st.button("Add to Study Buddy", type="primary"):
        with st.spinner("Reading your PDF..."):
            data, error = call(
                "POST", "/upload",
                files={"file": (file.name, file.getvalue(), "application/pdf")},
            )
        if error:
            st.error(error)
        else:
            st.success(f"Added {data['pages']} pages from {data['file']}")

    st.divider()
    st.header("📝 Quiz me")
    topic = st.text_input("Topic from your notes", placeholder="e.g. line breaks")
    if st.button("Make a quiz") and topic:
        with st.spinner("Writing questions..."):
            data, error = call("GET", "/quiz", params={"topic": topic})
        if error:
            st.error(error)
        else:
            state.quiz = data

    st.divider()
    if st.button("🗑️ Clear chat"):
        state.messages = []
        st.rerun()

if "quiz" in state:
    with st.container(border=True):
        st.subheader("📝 Quiz")
        st.markdown(state.quiz["questions"])
        if state.quiz["answers"]:
            with st.expander("✅ Show answers"):
                st.markdown(state.quiz["answers"])
        if st.button("Close quiz"):
            del state.quiz
            st.rerun()

picked = None
if not state.messages:
    st.markdown("#### 👋 Hi! What would you like to know?")
    ideas = ["Summarise my notes", "What are the key points?", "Explain the main idea simply"]
    for column, idea in zip(st.columns(3), ideas):
        if column.button(idea):
            picked = idea


def show(role, text, sources=""):
    with st.chat_message(role, avatar="🧑‍🎓" if role == "user" else "🤖"):
        st.markdown(text)
        if sources:
            st.caption(f"📌 Searched in: {sources}")


for message in state.messages:
    show(*message)

question = st.chat_input("Ask about your notes") or picked
if question:
    show("user", question)
    params = {"question": question}
    if state.messages:  # send the last exchange for follow-ups
        params["last_question"] = state.messages[-2][1]
        params["last_answer"] = state.messages[-1][1][:1000]
    with st.spinner("Thinking..."):
        data, error = call("GET", "/ask", params=params)
    if error:
        answer, sources = f"⚠️ {error}", ""
    else:
        answer = data["answer"]
        sources = ", ".join(f"{name} (page {page})" for name, page in data["sources"])
    show("assistant", answer, sources)
    state.messages += [("user", question, ""), ("assistant", answer, sources)]
