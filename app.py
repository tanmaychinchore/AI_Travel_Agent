"""
app.py — Streamlit chat-style frontend for the Agentic AI Travel Planner.

Sends user goals to the FastAPI backend and displays the generated travel
plan alongside agent reasoning steps and metadata.
"""

import streamlit as st
import requests

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="🌍 AI Travel Planner",
    page_icon="✈️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Custom CSS for a polished look
# ---------------------------------------------------------------------------

st.markdown("""
<style>
    .stApp {
        background: linear-gradient(135deg, #0f0c29, #302b63, #24243e);
    }
    .main-header {
        text-align: center;
        padding: 1rem 0;
        background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        font-size: 2.5rem;
        font-weight: 800;
    }
    .sub-header {
        text-align: center;
        color: #b0b0b0;
        font-size: 1.1rem;
        margin-bottom: 2rem;
    }
    .tool-card {
        background: rgba(255,255,255,0.05);
        border: 1px solid rgba(255,255,255,0.1);
        border-radius: 12px;
        padding: 1rem;
        margin-bottom: 0.8rem;
    }
    .metric-container {
        display: flex;
        gap: 1rem;
        margin-top: 1rem;
    }
</style>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------

with st.sidebar:
    st.markdown("## 🧭 How It Works")
    st.markdown("""
    This app uses a **ReAct (Reasoning + Acting)** AI agent to plan your trip:

    1. 🤔 **Think** — The agent reasons about your request
    2. 🔧 **Act** — It calls tools to gather real data:
       - 📍 **Search Places** — finds destinations via Nominatim
       - 🌤️ **Get Weather** — fetches forecasts from OpenWeatherMap
       - 💰 **Estimate Budget** — calculates costs for Indian destinations
    3. 👀 **Observe** — It reads tool results
    4. 🔄 **Repeat** — Steps 1–3 up to 3 times
    5. ✅ **Answer** — Generates a structured travel plan
    6. 🔍 **Critique** — A second AI pass reviews and refines the plan

    The agent is powered by **Grok (xAI)** and orchestrated with **LangChain**.
    """)

    st.divider()

    st.markdown("## 💡 Try These Prompts")
    example_prompts = [
        "Plan a 5-day trip to Goa for 2 people with a budget of ₹30,000",
        "Weekend trip from Mumbai to Manali in December",
        "Honeymoon in Kerala, 7 days, luxury budget",
        "3-day budget trip to Rajasthan covering Jaipur and Udaipur",
        "Family trip to Himachal Pradesh for 5 days in summer",
    ]
    for prompt in example_prompts:
        st.code(prompt, language=None)

    st.divider()

    st.markdown("## ⚙️ Settings")
    max_critique = st.slider(
        "Max critique rounds",
        min_value=0,
        max_value=4,
        value=2,
        help="Number of self-evaluation passes the AI will perform on the plan.",
    )

    api_url = st.text_input(
        "Backend URL",
        value="http://localhost:8000",
        help="The FastAPI backend address.",
    )

# ---------------------------------------------------------------------------
# Main area
# ---------------------------------------------------------------------------

st.markdown('<div class="main-header">✈️ AI Travel Planner</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="sub-header">Powered by Grok &bull; LangChain ReAct Agent &bull; Real-time data</div>',
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Chat history (session state)
# ---------------------------------------------------------------------------

if "messages" not in st.session_state:
    st.session_state.messages = []

# Display previous messages
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# ---------------------------------------------------------------------------
# Chat input
# ---------------------------------------------------------------------------

user_goal = st.chat_input("Describe your dream trip… e.g. '5-day Goa trip for ₹25,000'")

if user_goal:
    # Show user message
    st.session_state.messages.append({"role": "user", "content": user_goal})
    with st.chat_message("user"):
        st.markdown(user_goal)

    # Call backend
    with st.chat_message("assistant"):
        with st.spinner("🧠 Planning your perfect trip… this may take a minute"):
            try:
                response = requests.post(
                    f"{api_url}/plan",
                    json={
                        "goal": user_goal,
                        "max_critique_rounds": max_critique,
                    },
                    timeout=120,
                )
                response.raise_for_status()
                data = response.json()

                plan = data.get("plan", "No plan returned.")
                tool_calls = data.get("tool_calls", [])
                critique_rounds = data.get("critique_rounds", 0)
                steps = data.get("steps", [])

                # Display the plan
                st.markdown(plan)

                # Metadata metrics
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("🔧 Tool Calls", len(tool_calls))
                with col2:
                    st.metric("🔍 Critique Rounds", critique_rounds)
                with col3:
                    st.metric("📝 Reasoning Steps", len(steps))

                # Expandable agent reasoning
                with st.expander("🧠 Agent Reasoning Steps", expanded=False):
                    if steps:
                        for step in steps:
                            st.info(step)
                    else:
                        st.write("No intermediate steps recorded.")

                # Expandable tool call details
                with st.expander("🔧 Tool Call Details", expanded=False):
                    if tool_calls:
                        for tc in tool_calls:
                            st.markdown(f"**Step {tc['step']}** — `{tc['tool']}`")
                            st.markdown(f"**Input:** {tc['input']}")
                            st.markdown(f"**Output:** {tc['output'][:300]}{'…' if len(tc['output']) > 300 else ''}")
                            st.divider()
                    else:
                        st.write("No tool calls were made.")

                # Save assistant response
                st.session_state.messages.append({"role": "assistant", "content": plan})

            except requests.exceptions.ConnectionError:
                st.error(
                    "❌ Cannot connect to the backend. "
                    "Make sure the FastAPI server is running:\n\n"
                    "```\npython main.py\n```"
                )
            except requests.exceptions.Timeout:
                st.error(
                    "⏱️ The request timed out. The agent may need more time — "
                    "try a simpler prompt or increase the timeout."
                )
            except requests.exceptions.HTTPError as e:
                st.error(f"❌ Server error: {e.response.status_code} — {e.response.text}")
            except Exception as e:
                st.error(f"❌ An unexpected error occurred: {str(e)}")
