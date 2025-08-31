import streamlit as st
import requests

API_BASE_URL = "http://localhost:8000"  # Update if needed

# ---------- Initialize Session ID ----------
if "session_id" not in st.session_state:
    res = requests.post(f"{API_BASE_URL}/start_session")
    if res.status_code == 200:
        st.session_state.session_id = res.json()["session_id"]
        st.session_state.chat_history = []  # Clear chat history on new session
    else:
        st.error("⚠️ Failed to initialize session.")
        st.stop()

# ---------- Page Settings ----------
st.set_page_config(page_title="AI Financial Assistant", layout="wide")
st.title("💸 AI-Powered Financial Assistant")
st.caption(f"🆔 Session ID: `{st.session_state.session_id}`")

st.markdown(
    """
    Welcome to your AI-powered financial assistant!  
    Upload your bank statement, get smart insights, and ask finance-related questions—all in one place.
    """
)

# ---------- Step 1: Upload Bank Statement ----------
st.subheader("📁 Step 1: Upload Bank Statement")

with st.expander("Upload CSV or PDF file", expanded=True):
    uploaded_file = st.file_uploader("Select your bank statement (CSV or PDF)", type=["csv", "pdf"])

    if uploaded_file:
        files = {"file": (uploaded_file.name, uploaded_file, uploaded_file.type)}
        with st.spinner("🔍 Analyzing your statement..."):
            res = requests.post(
                f"{API_BASE_URL}/analyze",
                files=files,
                params={"session_id": st.session_state.session_id}
            )
        if res.status_code == 200:
            data = res.json()
            st.success("✅ Analysis complete!")
            st.write("### Summary:")
            st.json(data["summary"])

            # Append system message to chat history
            system_msg = (
                f"Analysis Summary: Total Income ₹{data['summary']['income_summary']['total_income']}, "
                f"Total Expense ₹{data['summary']['expense_summary']['total_expense']}, "
                f"Net Savings ₹{data['summary']['savings_summary']['net_savings']}"
            )
            st.session_state.chat_history.append(("System", system_msg))
        else:
            st.error(f"❌ Upload failed: {res.json().get('error')}")

# ---------- Step 2: Ask a Financial Question ----------
st.subheader("💬 Step 2: Ask a Question")

with st.form(key="ask_form"):
    question = st.text_input("💡 Example: What’s my highest spending category?")
    submit = st.form_submit_button("Ask")

    if submit:
        if not question.strip():
            st.warning("Please enter a question.")
        else:
            with st.spinner("🤖 Thinking..."):
                res = requests.post(
                    f"{API_BASE_URL}/ask_llm",
                    params={"question": question, "session_id": st.session_state.session_id}
                )
            if res.status_code == 200:
                st.success("💬 Answer:")
                st.write(res.json()["response"])
                # Store in chat history
                st.session_state.chat_history.append((question, res.json()["response"]))
            else:
                st.error(f"❌ Error: {res.json().get('error')}")

# ---------- Chat History ----------
if "chat_history" in st.session_state:
    st.subheader("📜 Conversation History")
    for q, a in reversed(st.session_state.chat_history):
        if q == "System":
            with st.expander(f"⚙️ {q} Message", expanded=False):
                st.markdown(f"*{a}*")
        else:
            with st.expander(f"Q: {q}", expanded=False):
                st.markdown(f"**A:** {a}")

# ---------- Step 3: Clear Memory ----------
st.subheader("🧹 Step 3: Clear Assistant Memory (Optional)")

if st.button("Clear Assistant Memory"):
    res = requests.post(
        f"{API_BASE_URL}/clear_memory",
        params={"session_id": st.session_state.session_id}
    )
    if res.status_code == 200:
        st.success("🧠 Memory cleared successfully!")
        st.session_state.chat_history = []
    else:
        st.error("❌ Failed to clear memory.")

