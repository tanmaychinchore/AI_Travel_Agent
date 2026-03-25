"""
main.py — FastAPI backend for the Agentic AI Travel Planner.

# ============================================================================
#  README — HOW TO RUN THIS PROJECT
# ============================================================================
#
#  1. GETTING FREE API KEYS
#     ─────────────────────
#     • Grok (xAI) API Key:
#       - Sign up at https://console.x.ai/
#       - Navigate to API Keys and create a new key
#       - Copy the key into .env as GROK_API_KEY=your_key_here
#
#     • OpenWeatherMap API Key (optional — fallback data is used when missing):
#       - Sign up at https://openweathermap.org/api
#       - Go to "API keys" in your account dashboard
#       - Copy the default key into .env as OPENWEATHER_API_KEY=your_key_here
#       - The free tier supports up to 60 calls/minute
#
#  2. INSTALLING DEPENDENCIES
#     ───────────────────────
#     pip install -r requirements.txt
#
#  3. RUNNING THE APPLICATION
#     ───────────────────────
#     Terminal 1 (backend):
#       python main.py
#
#     Terminal 2 (frontend):
#       streamlit run app.py
#
#     Then open http://localhost:8501 in your browser.
#
#  4. TESTING THE API DIRECTLY
#     ────────────────────────
#     curl -X POST http://localhost:8000/plan \\
#       -H "Content-Type: application/json" \\
#       -d '{"goal": "Plan a 5-day trip to Goa for 2 people with ₹30,000 budget"}'
#
# ============================================================================

Endpoints:
  POST /plan   — Generate a travel plan via the ReAct agent
  GET  /health — Health-check
  GET  /tools  — List available tools
"""

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import List, Optional

from agent import run_travel_agent
from tools import ALL_TOOLS


# ---------------------------------------------------------------------------
# Pydantic models
# ---------------------------------------------------------------------------

class PlanRequest(BaseModel):
    """Request body for the /plan endpoint."""
    goal: str = Field(
        ...,
        description="The travel planning goal, e.g. 'Plan a 5-day trip to Goa'",
        examples=["Plan a 5-day trip to Goa for 2 people with a budget of ₹30,000"],
    )
    max_critique_rounds: int = Field(
        default=2,
        ge=0,
        le=5,
        description="Maximum number of self-critique iterations (0–5).",
    )


class ToolCallRecord(BaseModel):
    """A single tool invocation record."""
    step: int
    tool: str
    input: str
    output: str


class PlanResponse(BaseModel):
    """Response body for the /plan endpoint."""
    plan: str
    tool_calls: List[ToolCallRecord]
    critique_rounds: int
    steps: List[str]


class HealthResponse(BaseModel):
    """Response body for the /health endpoint."""
    status: str


class ToolInfo(BaseModel):
    """Description of an available tool."""
    name: str
    description: str


class ToolsResponse(BaseModel):
    """Response body for the /tools endpoint."""
    tools: List[ToolInfo]


# ---------------------------------------------------------------------------
# FastAPI app
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Agentic AI Travel Planner",
    description=(
        "An AI-powered travel planning API that uses a ReAct agent with "
        "Grok LLM to generate detailed, budget-aware travel itineraries "
        "for Indian destinations."
    ),
    version="1.0.0",
)

# CORS — allow all origins for development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.post("/plan", response_model=PlanResponse)
async def create_plan(request: PlanRequest):
    """Generate a travel plan using the ReAct agent.

    Accepts a travel goal string and optional critique-round limit.
    Returns the plan, tool-call records, critique metadata, and reasoning steps.
    """
    result = run_travel_agent(
        goal=request.goal,
        max_critique_rounds=request.max_critique_rounds,
    )
    return PlanResponse(
        plan=result["plan"],
        tool_calls=[ToolCallRecord(**tc) for tc in result["tool_calls"]],
        critique_rounds=result["critique_rounds"],
        steps=result["steps"],
    )


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Return a simple health-check response."""
    return HealthResponse(status="ok")


@app.get("/tools", response_model=ToolsResponse)
async def list_tools():
    """List all tools available to the travel-planning agent."""
    tools_info = [
        ToolInfo(name=tool.name, description=tool.description)
        for tool in ALL_TOOLS
    ]
    return ToolsResponse(tools=tools_info)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
