# 🌍 Agentic AI Travel Planner

An intelligent, AI-powered travel planning application that uses a **ReAct (Reasoning + Acting) agent** to generate detailed, budget-aware travel itineraries for Indian destinations. Built with LangChain, Groq LLM, FastAPI, and Streamlit.

---

## 📑 Table of Contents

- [Summary](#-summary)
- [Architecture](#-architecture)
- [Data Flow](#-data-flow)
- [Sequence Diagram](#-sequence-diagram)
- [Use Cases](#-use-cases)
- [Project Structure](#-project-structure)
- [Installation](#-installation)
- [Configuration](#-configuration)
- [Running the Application](#-running-the-application)
- [API Endpoints](#-api-endpoints)
- [Tech Stack](#-tech-stack)
- [Example Prompts](#-example-prompts)
- [Deployment](#-deployment)

---

## 📝 Summary

This project implements an **agentic AI system** where an LLM (Large Language Model) autonomously decides which tools to call, gathers real-time data, and composes a complete travel plan — all without human intervention between steps.

### Key Capabilities

| Feature | Description |
|---------|-------------|
| 🤖 **ReAct Agent** | Thinks step-by-step, decides which tools to use, and iterates |
| 📍 **Place Search** | Finds destinations and attractions via Nominatim (OpenStreetMap) |
| 🌤️ **Weather Forecasting** | Fetches 5-day weather via OpenWeatherMap (with offline fallback) |
| 💰 **Budget Estimation** | Calculates itemised INR costs for 7+ Indian destinations |
| 💱 **Currency Guidance** | Provides local currency info, exchange tips, payment methods |
| 🔍 **Self-Critique** | A second AI pass reviews and refines the generated plan |
| 💬 **Chat Interface** | Conversational Streamlit UI with history and reasoning transparency |

---

## 🏗️ Architecture

```
┌──────────────────────────────────────────────────────────┐
│                    STREAMLIT FRONTEND                     │
│              (app.py — Chat UI on port 8501)              │
│  ┌────────────┐  ┌──────────────┐  ┌──────────────────┐  │
│  │ Chat Input  │  │  Plan View   │  │ Reasoning Steps  │  │
│  └─────┬──────┘  └──────▲───────┘  └──────▲───────────┘  │
│        │                │                  │              │
└────────┼────────────────┼──────────────────┼──────────────┘
         │ POST /plan     │ JSON Response    │
         ▼                │                  │
┌────────┴────────────────┴──────────────────┴──────────────┐
│                    FASTAPI BACKEND                         │
│              (main.py — REST API on port 8000)             │
│  ┌──────────┐  ┌────────────┐  ┌───────────────────────┐  │
│  │ /plan    │  │  /health   │  │  /tools               │  │
│  └────┬─────┘  └────────────┘  └───────────────────────┘  │
│       │                                                    │
└───────┼────────────────────────────────────────────────────┘
        │
        ▼
┌───────────────────────────────────────────────────────────┐
│                   AGENT ORCHESTRATOR                       │
│                      (agent.py)                            │
│                                                            │
│  ┌─────────────────────────────────────────────────────┐   │
│  │              ReAct Agent Loop                        │   │
│  │  Thought → Action → Observation → ... → Answer      │   │
│  └──────────┬──────────────────────────────────┬───────┘   │
│             │                                  │           │
│             ▼                                  ▼           │
│  ┌──────────────────┐              ┌───────────────────┐   │
│  │   Groq LLM API   │              │  Self-Critique    │   │
│  │  (LLaMA 3.3 70B) │              │  Loop (≤2 rounds) │   │
│  └──────────────────┘              └───────────────────┘   │
│             │                                              │
│             ▼                                              │
│  ┌──────────────────────────────────────────────────────┐  │
│  │                    TOOLS (tools.py)                   │  │
│  │  ┌──────────────┐ ┌─────────────┐ ┌──────────────┐   │  │
│  │  │search_places │ │ get_weather │ │est_budget    │   │  │
│  │  │ (Nominatim)  │ │(OpenWeather)│ │(Hardcoded)   │   │  │
│  │  └──────────────┘ └─────────────┘ └──────────────┘   │  │
│  └──────────────────────────────────────────────────────┘  │
└───────────────────────────────────────────────────────────┘
```

---

## 🔄 Data Flow

```
User Input (e.g. "Plan a 5-day Goa trip for ₹30,000")
    │
    ▼
┌─ Streamlit Frontend ─────────────────────────────────────┐
│  Sends POST /plan { goal, max_critique_rounds }           │
└───────────────────────────────┬───────────────────────────┘
                                │
                                ▼
┌─ FastAPI Backend ─────────────────────────────────────────┐
│  Validates request → Calls run_travel_agent()              │
└───────────────────────────────┬───────────────────────────┘
                                │
                                ▼
┌─ Agent Executor ──────────────────────────────────────────┐
│  1. LLM reasons about the query (Thought)                  │
│  2. LLM selects a tool (Action)                            │
│  3. Tool executes and returns data (Observation)           │
│  4. Repeat steps 1-3 (up to 3 tool calls)                  │
│  5. LLM generates structured travel plan (Final Answer)    │
└───────────────────────────────┬───────────────────────────┘
                                │
                                ▼
┌─ Self-Critique Loop ─────────────────────────────────────┐
│  1. Second LLM call evaluates plan (6 criteria)            │
│  2. If APPROVED → return plan                              │
│  3. If NEEDS REVISION → revise and re-evaluate             │
│  4. Max 2 critique rounds                                  │
└───────────────────────────────┬───────────────────────────┘
                                │
                                ▼
┌─ Response ────────────────────────────────────────────────┐
│  { plan, tool_calls[], critique_rounds, steps[] }          │
│  Displayed as Markdown + metrics + expandable reasoning    │
└───────────────────────────────────────────────────────────┘
```

---

## 📊 Sequence Diagram

```
User          Streamlit        FastAPI        Agent         Groq LLM       Tools
 │                │                │            │              │             │
 │─── query ─────▶│                │            │              │             │
 │                │── POST /plan ─▶│            │              │             │
 │                │                │─ invoke() ─▶│              │             │
 │                │                │            │── Thought ──▶│             │
 │                │                │            │◀── Action ───│             │
 │                │                │            │── execute() ──────────────▶│
 │                │                │            │◀── Observation ───────────│
 │                │                │            │── Thought ──▶│             │
 │                │                │            │◀── Action ───│             │
 │                │                │            │── execute() ──────────────▶│
 │                │                │            │◀── Observation ───────────│
 │                │                │            │── Thought ──▶│             │
 │                │                │            │◀─ Final Ans ─│             │
 │                │                │            │              │             │
 │                │                │      ┌─ Critique Loop ─┐  │             │
 │                │                │      │  evaluate plan   │  │             │
 │                │                │      │── critique() ───▶│  │             │
 │                │                │      │◀── APPROVED ────│  │             │
 │                │                │      └──────────────────┘  │             │
 │                │                │            │              │             │
 │                │                │◀── result ─│              │             │
 │                │◀── JSON ───────│            │              │             │
 │◀── rendered ───│                │            │              │             │
```

---

## 🎯 Use Cases

### Use Case 1: Budget Trip Planning
> **Actor:** Budget traveler  
> **Input:** *"Plan a 5-day trip to Goa for 2 people with a budget of ₹30,000"*  
> **Agent Actions:** Searches Goa attractions → Checks weather → Estimates budget (budget tier)  
> **Output:** Day-by-day itinerary with budget-friendly stays, local food spots, and total ₹ breakdown

### Use Case 2: Luxury Honeymoon
> **Actor:** Newlywed couple  
> **Input:** *"Honeymoon in Kerala, 7 days, luxury budget"*  
> **Agent Actions:** Searches Kerala resorts/backwaters → Checks seasonal weather → Estimates luxury costs  
> **Output:** Romantic itinerary with premium houseboats, spa resorts, and currency/tipping guide

### Use Case 3: Seasonal Travel Advisory
> **Actor:** Adventure traveler  
> **Input:** *"Weekend trip from Mumbai to Manali in December"*  
> **Agent Actions:** Searches Manali → Checks December weather (snowfall) → Estimates mid-tier budget  
> **Output:** Winter travel plan with snow activities, warm packing list, and weather warnings

### Use Case 4: Multi-City Tour
> **Actor:** Family group  
> **Input:** *"3-day budget trip to Rajasthan covering Jaipur and Udaipur"*  
> **Agent Actions:** Searches both cities → Checks weather → Estimates inter-city travel costs  
> **Output:** Optimised 2-city itinerary with transport logistics and palace entry fees

---

## 📁 Project Structure

```
AI_Travel_Agent/
├── .env                # API keys (GROQ_API_KEY, OPENWEATHER_API_KEY)
├── .gitignore          # Excludes .env, __pycache__, .venv
├── requirements.txt    # Pinned Python dependencies
├── prompts.py          # System prompt + critique prompt templates
├── tools.py            # 3 LangChain tools (places, weather, budget)
├── agent.py            # ReAct agent builder + critique loop + orchestrator
├── main.py             # FastAPI REST API (backend)
├── app.py              # Streamlit chat UI (frontend)
└── README.md           # This file
```

---

## ⚙️ Installation

### Prerequisites
- **Python 3.10+** installed
- **pip** package manager
- **Git** for version control

### Steps

```bash
# 1. Clone the repository
git clone https://github.com/tanmaychinchore/AI_Travel_Agent.git
cd AI_Travel_Agent

# 2. (Optional) Create a virtual environment
python -m venv .venv
.venv\Scripts\activate      # Windows
# source .venv/bin/activate  # macOS/Linux

# 3. Install dependencies
pip install -r requirements.txt
```

---

## 🔑 Configuration

Create a `.env` file in the project root:

```env
GROQ_API_KEY=gsk_your_groq_api_key_here
OPENWEATHER_API_KEY=your_openweather_key_here
```

### Getting API Keys

| API | URL | Cost | Required? |
|-----|-----|------|-----------|
| **Groq** | [console.groq.com](https://console.groq.com/) | Free | ✅ Yes |
| **OpenWeatherMap** | [openweathermap.org/api](https://openweathermap.org/api) | Free (60 calls/min) | ❌ Optional (fallback data available) |

> **Note:** Nominatim (place search) requires no API key.

---

## 🚀 Running the Application

### Start both servers:

**Terminal 1 — Backend:**
```bash
python main.py
# Server starts at http://localhost:8000
```

**Terminal 2 — Frontend:**
```bash
python -m streamlit run app.py
# Opens browser at http://localhost:8501
```

### Quick API Test (no frontend needed):
```bash
curl -X POST http://localhost:8000/plan ^
  -H "Content-Type: application/json" ^
  -d "{\"goal\": \"Plan a 5-day trip to Goa for 2 people with ₹30,000 budget\"}"
```

---

## 🔌 API Endpoints

| Method | Endpoint | Description | Request Body |
|--------|----------|-------------|--------------|
| `POST` | `/plan` | Generate a travel plan | `{ "goal": str, "max_critique_rounds": int }` |
| `GET` | `/health` | Health check | — |
| `GET` | `/tools` | List available agent tools | — |

### POST /plan Response Format
```json
{
  "plan": "## 🌍 Overview\n...",
  "tool_calls": [
    { "step": 1, "tool": "search_places", "input": "Goa beaches", "output": "..." }
  ],
  "critique_rounds": 1,
  "steps": ["Step 1: Used 'search_places'...", "Critique round 1: APPROVED ✅"]
}
```

---

## 🛠️ Tech Stack

| Component | Technology | Purpose |
|-----------|-----------|---------|
| **LLM** | Groq (LLaMA 3.3 70B) | Reasoning and plan generation |
| **Agent Framework** | LangChain ReAct | Tool selection and orchestration |
| **Backend** | FastAPI + Uvicorn | REST API server |
| **Frontend** | Streamlit | Chat-style web interface |
| **Place Search** | Nominatim (OpenStreetMap) | Free geocoding, no key needed |
| **Weather** | OpenWeatherMap | 5-day forecast (free tier) |
| **Budget Data** | Hardcoded INR rates | 7 Indian destinations + default |

---

## 💬 Example Prompts

```
"Plan a 5-day trip to Goa for 2 people with a budget of ₹30,000"
"Weekend trip from Mumbai to Manali in December"
"Honeymoon in Kerala, 7 days, luxury budget"
"3-day budget trip to Rajasthan covering Jaipur and Udaipur"
"Family trip to Himachal Pradesh for 5 days in summer"
```

---

## 🚢 Deployment

### Local Development (current setup)
Both servers run locally as described in [Running the Application](#-running-the-application).

### Production Deployment Options

#### Option A: Cloud VM (AWS EC2 / GCP / Azure)
```bash
# Install dependencies on the VM
pip install -r requirements.txt

# Run backend with production ASGI server
uvicorn main:app --host 0.0.0.0 --port 8000 --workers 4

# Run frontend
streamlit run app.py --server.port 8501 --server.address 0.0.0.0
```

#### Option B: Docker (Recommended)
```dockerfile
# Dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

#### Option C: Railway / Render (One-click)
1. Connect your GitHub repo
2. Set environment variables (`GROQ_API_KEY`, `OPENWEATHER_API_KEY`)
3. Set start command: `uvicorn main:app --host 0.0.0.0 --port $PORT`

---

## 📄 License

This project is built for academic purposes as part of **AI Lab CA-1, Semester VI**.

---

<p align="center">
  Built with ❤️ using LangChain, Groq, FastAPI, and Streamlit
</p>
