"""
Pydantic (v2) schemas used for request/response validation.
"""
from datetime import datetime
from typing import Optional, List

from pydantic import BaseModel, ConfigDict


class HCPBase(BaseModel):
    name: str
    specialty: Optional[str] = None
    hospital: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None


class HCPCreate(HCPBase):
    pass


class HCPOut(HCPBase):
    model_config = ConfigDict(from_attributes=True)
    id: str
    created_at: datetime


class InteractionCreate(BaseModel):
    hcp_id: str
    interaction_type: Optional[str] = "Meeting"
    interaction_datetime: Optional[datetime] = None
    attendees: Optional[str] = None
    topics_discussed: Optional[str] = None
    sentiment: Optional[str] = "neutral"
    outcomes: Optional[str] = None
    follow_up_actions: Optional[str] = None
    material_ids: Optional[List[str]] = []
    sample_ids: Optional[List[str]] = []


class InteractionUpdate(BaseModel):
    """All fields optional -- only supplied fields get patched (Edit Interaction tool)."""
    interaction_type: Optional[str] = None
    interaction_datetime: Optional[datetime] = None
    attendees: Optional[str] = None
    topics_discussed: Optional[str] = None
    sentiment: Optional[str] = None
    outcomes: Optional[str] = None
    follow_up_actions: Optional[str] = None


class InteractionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    hcp_id: str
    interaction_type: str
    interaction_datetime: datetime
    attendees: Optional[str] = None
    topics_discussed: Optional[str] = None
    sentiment: str
    outcomes: Optional[str] = None
    follow_up_actions: Optional[str] = None
    ai_summary: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class ChatRequest(BaseModel):
    """Payload sent from the conversational side-panel."""
    message: str
    hcp_id: Optional[str] = None
    # lets the frontend keep a running LangGraph thread/session id
    thread_id: Optional[str] = "default-session"


class ChatResponse(BaseModel):
    reply: str
    tool_calls: List[str] = []
    interaction: Optional[InteractionOut] = None
