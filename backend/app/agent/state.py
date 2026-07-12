"""
Shared state object threaded through every node of the LangGraph agent.
"""
from typing import Optional, List, TypedDict


class AgentState(TypedDict, total=False):
    # conversation
    user_message: str
    thread_id: str
    hcp_id: Optional[str]

    # routing
    intent: str                 # which tool the router picked
    tool_calls: List[str]       # audit trail of tools actually invoked

    # working data
    extracted_entities: dict    # entities pulled from free text by the LLM
    interaction_id: Optional[str]
    db_session: object          # SQLAlchemy session (not serialized, just passed through)

    # output
    reply: str
