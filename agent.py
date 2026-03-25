"""
agent.py — ReAct agent and orchestration logic for the Agentic AI Travel Planner.

Builds a LangChain ReAct agent powered by Grok (xAI) that uses travel-planning
tools, supports conversational memory, and includes a self-critique loop.
"""

import os
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain.agents import create_react_agent, AgentExecutor
from langchain.memory import ConversationBufferWindowMemory
from langchain.prompts import PromptTemplate

from prompts import SYSTEM_PROMPT, CRITIQUE_PROMPT
from tools import ALL_TOOLS

load_dotenv()


# ---------------------------------------------------------------------------
# 1. LLM factory
# ---------------------------------------------------------------------------

def get_llm(temperature: float = 0.7) -> ChatOpenAI:
    """Return a ChatOpenAI instance configured to use the Groq API.

    Args:
        temperature: Sampling temperature (0.0–1.0). Default 0.7.

    Returns:
        A ChatOpenAI object pointing at the Groq endpoint.
    """
    api_key = os.getenv("GROQ_API_KEY", "")
    if not api_key or api_key == "placeholder":
        raise ValueError(
            "GROQ_API_KEY is not set. Please add a valid key to your .env file.\n"
            "Get one free at https://console.groq.com/"
        )

    return ChatOpenAI(
        openai_api_key=api_key,
        openai_api_base="https://api.groq.com/openai/v1",
        model_name="llama-3.3-70b-versatile",
        temperature=temperature,
    )


# ---------------------------------------------------------------------------
# 2. ReAct prompt template
# ---------------------------------------------------------------------------

REACT_TEMPLATE = SYSTEM_PROMPT + """

You have access to the following tools:

{tools}

Tool names: {tool_names}

Use the following STRICT format for every response:

Question: the user's travel planning request
Thought: reason step-by-step about what tool to use next
Action: the tool name (must be one of [{tool_names}])
Action Input: the input to pass to the tool
Observation: the tool's output (you will receive this automatically)
... (repeat Thought/Action/Action Input/Observation as needed, max 3 iterations)
Thought: I now have enough information to create a complete travel plan
Final Answer: the complete, well-structured travel plan

Begin!

Previous conversation:
{chat_history}

Question: {input}
{agent_scratchpad}"""

react_prompt = PromptTemplate(
    input_variables=["input", "tools", "tool_names", "agent_scratchpad", "chat_history"],
    template=REACT_TEMPLATE,
)


# ---------------------------------------------------------------------------
# 3. Agent executor builder
# ---------------------------------------------------------------------------

def build_agent_executor() -> AgentExecutor:
    """Build and return a fully configured AgentExecutor.

    The executor uses:
    - Grok LLM via the xAI API
    - Three travel-planning tools (search_places, get_weather, estimate_budget)
    - ReAct prompting strategy
    - Conversation memory (last 3 exchanges)
    - Verbose logging for observability

    Returns:
        An AgentExecutor ready to invoke with a user goal string.
    """
    llm = get_llm(temperature=0.7)

    agent = create_react_agent(
        llm=llm,
        tools=ALL_TOOLS,
        prompt=react_prompt,
    )

    memory = ConversationBufferWindowMemory(
        k=3,
        memory_key="chat_history",
        return_messages=False,
    )

    executor = AgentExecutor(
        agent=agent,
        tools=ALL_TOOLS,
        memory=memory,
        verbose=True,
        max_iterations=6,
        handle_parsing_errors=True,
        return_intermediate_steps=True,
    )

    return executor


# ---------------------------------------------------------------------------
# 4. Plan critique (self-evaluation)
# ---------------------------------------------------------------------------

def critique_plan(plan: str, user_goal: str) -> dict:
    """Use a second Grok call to evaluate and optionally revise a travel plan.

    Args:
        plan: The generated travel plan text.
        user_goal: The original user request string.

    Returns:
        A dict with keys:
          - approved (bool): True if the critique starts with "APPROVED"
          - revised_plan (str): The (possibly improved) plan text
          - feedback (str): Reviewer comments
    """
    try:
        llm = get_llm(temperature=0.1)
        critique_prompt_text = CRITIQUE_PROMPT.format(
            user_goal=user_goal,
            plan=plan,
        )
        response = llm.invoke(critique_prompt_text)
        response_text = response.content if hasattr(response, "content") else str(response)

        approved = response_text.strip().upper().startswith("APPROVED")

        return {
            "approved": approved,
            "revised_plan": response_text if not approved else plan,
            "feedback": response_text,
        }

    except Exception as e:
        # If critique fails, approve the original plan to avoid blocking
        return {
            "approved": True,
            "revised_plan": plan,
            "feedback": f"Critique unavailable: {str(e)}. Original plan approved by default.",
        }


# ---------------------------------------------------------------------------
# 5. Orchestrator
# ---------------------------------------------------------------------------

def run_travel_agent(goal: str, max_critique_rounds: int = 2) -> dict:
    """Run the full travel-planning pipeline: agent → critique → (optional revision).

    Args:
        goal: The user's travel planning request.
        max_critique_rounds: Maximum number of self-critique iterations (default 2).

    Returns:
        A dict with keys:
          - plan (str): The final travel plan
          - tool_calls (list[dict]): Records of each tool invocation
          - critique_rounds (int): How many critique iterations were performed
          - steps (list[str]): Human-readable reasoning steps
    """
    try:
        executor = build_agent_executor()

        # Run the agent
        result = executor.invoke({"input": goal})

        plan = result.get("output", "No plan generated.")

        # Extract intermediate steps for transparency
        intermediate_steps = result.get("intermediate_steps", [])
        tool_calls = []
        steps = []

        for i, (agent_action, observation) in enumerate(intermediate_steps):
            tool_call = {
                "step": i + 1,
                "tool": agent_action.tool,
                "input": agent_action.tool_input,
                "output": str(observation)[:500],  # Truncate long outputs
            }
            tool_calls.append(tool_call)
            steps.append(
                f"Step {i + 1}: Used '{agent_action.tool}' "
                f"with input '{agent_action.tool_input}'"
            )

        # Self-critique loop
        critique_rounds = 0
        for _ in range(max_critique_rounds):
            critique_result = critique_plan(plan, goal)
            critique_rounds += 1
            steps.append(
                f"Critique round {critique_rounds}: "
                f"{'APPROVED ✅' if critique_result['approved'] else 'NEEDS REVISION 🔄'}"
            )

            if critique_result["approved"]:
                break

            # Use the revised plan for the next round
            plan = critique_result["revised_plan"]

        return {
            "plan": plan,
            "tool_calls": tool_calls,
            "critique_rounds": critique_rounds,
            "steps": steps,
        }

    except ValueError as e:
        # API key errors, etc.
        return {
            "plan": f"⚠️ Configuration error: {str(e)}",
            "tool_calls": [],
            "critique_rounds": 0,
            "steps": [f"Error: {str(e)}"],
        }
    except Exception as e:
        return {
            "plan": f"❌ An error occurred while generating your travel plan: {str(e)}",
            "tool_calls": [],
            "critique_rounds": 0,
            "steps": [f"Error: {str(e)}"],
        }
