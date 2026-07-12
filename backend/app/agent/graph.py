"""
Builds the LangGraph state machine for the HCP Log Interaction agent.

Flow:
    START -> router (LLM classifies intent) -> one of the 5 tool nodes, or
    a plain "chat" node for anything that isn't a CRM action -> END

The router node is itself an LLM call (Groq, llama-3.3-70b-versatile is used
here because intent routing benefits from a stronger model than the small
gemma2-9b-it used for pure extraction). This is what makes the agent
"conversational": a rep can type/speak naturally ("log that I met Dr. Sharma
about OncoBoost, she was positive" / "change the sentiment on that to
neutral" / "what did we talk about with Dr. Sharma last time?" / "what
should I follow up on?" / "any brochures on OncoBoost?") and the agent picks
the right tool without the rep needing to know the CRM's data model.

Greetings, small talk, or anything that isn't actually describing/requesting
a CRM action are routed to "chat" instead of being force-classified into one
of the 5 tools -- this avoids writing junk rows to the Interactions table.
"""
from langgraph.graph import StateGraph, END

from app.agent.state import AgentState
from app.agent.tools import TOOL_REGISTRY
from app.core.llm import chat_complete

ROUTER_SYSTEM_PROMPT = """You are the router for a pharma CRM's HCP interaction agent.
Classify the field representative's message into exactly one of these intents:

- log_interaction: the rep is describing a new visit/call/email to record, with
  actual content about what happened (who, what was discussed, outcome, etc.)
- edit_interaction: the rep wants to change/correct something already logged
- get_hcp_history: the rep is asking what happened in past interactions
- suggest_followups: the rep is asking what to do next / follow-up ideas
- search_materials: the rep is asking about available brochures/samples/collateral
- chat: greetings, small talk, thanks, unclear or incomplete messages, or anything
  that is NOT actually describing or requesting a CRM action

Return ONLY the intent name, nothing else."""

CHAT_SYSTEM_PROMPT = """You are a friendly assistant embedded in a pharma field rep's
CRM. The rep just sent a message that isn't a CRM action (a greeting, small talk,
or an unclear request). Reply briefly and naturally, and if helpful, remind them
you can log interactions, pull HCP history, suggest follow-ups, or find materials."""

VALID_INTENTS = set(TOOL_REGISTRY) | {"chat"}


def route(state: AgentState) -> dict:
    """Router node: asks the LLM which tool (or plain chat) best matches the rep's message."""
    try:
        raw_intent = chat_complete(
            prompt=state["user_message"],
            system=ROUTER_SYSTEM_PROMPT,
            temperature=0.0,
        ).strip().lower()
    except Exception:
        raw_intent = ""

    # Strip stray punctuation/quotes the LLM might add around the bare word
    intent = raw_intent.strip(" .\"'`\n")

    if intent not in VALID_INTENTS:
        # Safe default: if we can't confidently classify it, just chat --
        # never silently fall back into a DB-writing tool like log_interaction.
        intent = "chat"

    return {"intent": intent}


def chat(state: AgentState) -> dict:
    """Chat node: handles greetings/small talk/ambiguous messages without touching the DB."""
    try:
        reply = chat_complete(
            prompt=state["user_message"],
            system=CHAT_SYSTEM_PROMPT,
            temperature=0.3,
        ).strip()
    except Exception:
        reply = (
            "Hi! I can log interactions, pull up an HCP's history, suggest "
            "follow-ups, or find relevant materials -- just tell me what you need."
        )

    return {
        "reply": reply,
        "tool_calls": state.get("tool_calls", []) + ["chat"],
    }


def build_agent_graph():
    graph = StateGraph(AgentState)

    graph.add_node("route", route)
    graph.add_node("chat", chat)
    for name, fn in TOOL_REGISTRY.items():
        graph.add_node(name, fn)

    graph.set_entry_point("route")

    graph.add_conditional_edges(
        "route",
        lambda state: state["intent"],
        {name: name for name in VALID_INTENTS},
    )

    graph.add_edge("chat", END)
    for name in TOOL_REGISTRY:
        graph.add_edge(name, END)

    return graph.compile()


# compiled once at import time and reused across requests
agent_executor = build_agent_graph()