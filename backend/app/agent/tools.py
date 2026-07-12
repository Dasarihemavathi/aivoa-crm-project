"""
The five LangGraph "tools" available to the HCP-interaction agent.

Each tool is a plain Python function (LangGraph tool nodes call these) that:
  1. reads whatever it needs from `state`
  2. talks to the DB and/or the Groq LLM
  3. returns a dict of state updates

1. log_interaction   - turns free text into a structured Interaction row (LLM extraction)
2. edit_interaction   - patches an already-logged interaction
3. get_hcp_history    - pulls recent interaction history for context/grounding
4. suggest_followups  - LLM proposes next-best-actions for the rep
5. search_materials   - finds relevant brochures/samples to attach to the interaction
"""
import json
from datetime import datetime

from sqlalchemy.orm import Session

from app import models
from app.agent.state import AgentState
from app.core.llm import chat_complete, extract_json

EXTRACTION_SYSTEM_PROMPT = """You are a clinical-sales data extraction assistant for a
pharmaceutical CRM. Given a field representative's free-text or voice-transcribed note
about a visit with a Healthcare Professional (HCP), extract structured fields.

Return ONLY a JSON object with these keys:
  interaction_type: one of ["Meeting", "Call", "Email", "Conference", "Sample Drop"]
  topics_discussed: short paragraph, plain text
  sentiment: one of ["positive", "neutral", "negative"]
  outcomes: short paragraph, plain text (agreements / decisions made)
  follow_up_actions: short paragraph, plain text (next steps)
  materials_mentioned: array of material/brochure names mentioned, if any
  samples_mentioned: array of sample/product names mentioned, if any

Do not include markdown fences or commentary, JSON only."""

PATCH_SYSTEM_PROMPT = """You are a clinical-sales data extraction assistant for a
pharmaceutical CRM. You are given the current state of an already-logged interaction
record and a rep's request to change something about it.

Return ONLY a JSON object containing just the fields that should change, using these
field names exactly: interaction_type, sentiment, topics_discussed, outcomes,
follow_up_actions. Omit any field that should not change.

Do not include markdown fences or commentary, JSON only."""

FOLLOWUP_SYSTEM_PROMPT = """You are a pharmaceutical sales strategy assistant.
Given the notes from a rep's most recent interaction with a doctor, plus a short
history of past interactions, propose 2-4 concrete, specific follow-up actions
a field rep should take next. Be concrete (name documents, timeframes, next
meeting types). Return ONLY a JSON object: {"follow_ups": ["...", "..."]}"""

KEYWORD_SYSTEM_PROMPT = """You extract product, drug, or brochure names mentioned in
free text from a pharmaceutical field rep's notes. Return ONLY a JSON object:
{"keywords": ["...", "..."]}. If nothing is mentioned, return {"keywords": []}."""

VALID_INTERACTION_TYPES = {
    "meeting": "meeting",
    "call": "call",
    "email": "email",
    "conference": "conference",
    "sample drop": "sample_drop",
    "sample_drop": "sample_drop",
}


def _safe_llm_json(prompt: str, system: str) -> dict:
    """
    Calls the LLM and safely parses its JSON response.
    Returns {} on any failure (bad call, malformed JSON) instead of raising,
    so tool nodes can degrade gracefully rather than crashing the graph.
    """
    try:
        raw = chat_complete(prompt=prompt, system=system, json_mode=True)
        return extract_json(raw) or {}
    except Exception:
        return {}


# ---------------------------------------------------------------------------
# Tool 1: Log Interaction
# ---------------------------------------------------------------------------
def log_interaction(state: AgentState) -> dict:
    """
    Captures interaction data from the rep's free-text/voice note.
    Uses the LLM (Groq) to summarize the note and extract structured
    entities (type, sentiment, topics, outcomes, follow-ups, materials/samples).
    Persists a new Interaction row.
    """
    db: Session = state["db_session"]
    text = state["user_message"]

    hcp_id = state.get("hcp_id")
    if not hcp_id:
        return {
            "reply": "I couldn't tell which HCP this interaction is for. "
                     "Please select or search for an HCP first.",
            "tool_calls": state.get("tool_calls", []) + ["log_interaction (failed: no hcp_id)"],
        }

    extracted = _safe_llm_json(text, EXTRACTION_SYSTEM_PROMPT)
    if not extracted:
        return {
            "reply": "I had trouble understanding that note well enough to log it. "
                     "Could you rephrase or add a bit more detail?",
            "tool_calls": state.get("tool_calls", []) + ["log_interaction (failed: extraction)"],
        }

    # Normalize interaction type
    interaction_type = extracted.get("interaction_type")
    interaction_type = VALID_INTERACTION_TYPES.get(
        str(interaction_type).strip().lower(),
        "meeting",
    )

    interaction = models.Interaction(
        hcp_id=hcp_id,
        interaction_type=interaction_type,
        interaction_datetime=datetime.utcnow(),
        topics_discussed=extracted.get("topics_discussed", text),
        sentiment=extracted.get("sentiment", "neutral"),
        outcomes=extracted.get("outcomes", ""),
        follow_up_actions=extracted.get("follow_up_actions", ""),
        raw_input_text=text,
        ai_summary=json.dumps(extracted),
    )
    db.add(interaction)
    db.commit()
    db.refresh(interaction)

    interaction_type_label = getattr(interaction.interaction_type, "value", interaction.interaction_type)
    sentiment_label = getattr(interaction.sentiment, "value", interaction.sentiment)

    reply = (
        f"Logged a {interaction_type_label} interaction "
        f"(sentiment: {sentiment_label}). "
        f"Outcomes: {interaction.outcomes or 'none noted'}."
    )

    return {
        "reply": reply,
        "interaction_id": interaction.id,
        "extracted_entities": extracted,
        "tool_calls": state.get("tool_calls", []) + ["log_interaction"],
    }


# ---------------------------------------------------------------------------
# Tool 2: Edit Interaction
# ---------------------------------------------------------------------------
def edit_interaction(state: AgentState) -> dict:
    """
    Allows modification of an already-logged interaction. Expects
    state['interaction_id'] to be set (either from a prior log_interaction
    call in the same session, or passed explicitly by the frontend), and uses
    the LLM to figure out *which* fields the user's message wants to change.
    """
    db: Session = state["db_session"]
    interaction_id = state.get("interaction_id")

    if not interaction_id:
        return {
            "reply": "I don't have an interaction selected to edit. "
                     "Open the interaction you'd like to change first.",
            "tool_calls": state.get("tool_calls", []) + ["edit_interaction (failed: no id)"],
        }

    interaction = db.query(models.Interaction).filter_by(id=interaction_id).first()
    if not interaction:
        return {
            "reply": "That interaction no longer exists.",
            "tool_calls": state.get("tool_calls", []) + ["edit_interaction (failed: not found)"],
        }

    patch_prompt = (
        f"Current interaction record:\n"
        f"type={interaction.interaction_type}, sentiment={interaction.sentiment}, "
        f"topics={interaction.topics_discussed}, outcomes={interaction.outcomes}, "
        f"follow_up={interaction.follow_up_actions}\n\n"
        f"User's requested change: \"{state['user_message']}\""
    )
    patch = _safe_llm_json(patch_prompt, PATCH_SYSTEM_PROMPT)
    if not patch:
        return {
            "reply": "I couldn't figure out what to change from that. "
                     "Could you be more specific about which field and new value?",
            "tool_calls": state.get("tool_calls", []) + ["edit_interaction (failed: patch)"],
        }

    changed_fields = []
    for field in ["interaction_type", "sentiment", "topics_discussed", "outcomes", "follow_up_actions"]:
        if patch.get(field):
            setattr(interaction, field, patch[field])
            changed_fields.append(field)

    interaction.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(interaction)

    return {
        "reply": f"Updated the interaction. Changed fields: {', '.join(changed_fields) or 'none'}.",
        "tool_calls": state.get("tool_calls", []) + ["edit_interaction"],
    }


# ---------------------------------------------------------------------------
# Tool 3: Get HCP History
# ---------------------------------------------------------------------------
def get_hcp_history(state: AgentState) -> dict:
    """
    Retrieves the last N interactions for the current HCP, so the agent
    (and the LLM prompts inside other tools) has grounding context, e.g.
    "what did we discuss last time", "has sentiment improved", etc.
    """
    db: Session = state["db_session"]
    hcp_id = state.get("hcp_id")
    if not hcp_id:
        return {
            "reply": "No HCP selected to fetch history for.",
            "tool_calls": state.get("tool_calls", []) + ["get_hcp_history (failed)"],
        }

    history = (
        db.query(models.Interaction)
        .filter_by(hcp_id=hcp_id)
        .order_by(models.Interaction.interaction_datetime.desc())
        .limit(5)
        .all()
    )

    if not history:
        summary = "No prior interactions on file for this HCP."
    else:
        lines = [
            f"- {h.interaction_datetime:%Y-%m-%d} ({h.interaction_type}, {h.sentiment}): "
            f"{h.topics_discussed or 'n/a'}"
            for h in history
        ]
        summary = "Recent interactions:\n" + "\n".join(lines)

    return {
        "reply": summary,
        "tool_calls": state.get("tool_calls", []) + ["get_hcp_history"],
    }


# ---------------------------------------------------------------------------
# Tool 4: Suggest Follow-ups
# ---------------------------------------------------------------------------
def suggest_followups(state: AgentState) -> dict:
    """
    Uses the LLM to propose next-best-actions based on the most recent
    interaction plus recent history (calls get_hcp_history internally).
    """
    history_update = get_hcp_history(state)
    history_text = history_update["reply"]

    prompt = (
        f"Most recent note from the rep: \"{state['user_message']}\"\n\n"
        f"{history_text}\n\n"
        f"Propose the next-best follow-up actions."
    )
    parsed = _safe_llm_json(prompt, FOLLOWUP_SYSTEM_PROMPT)
    follow_ups = parsed.get("follow_ups", [])

    reply = (
        "Suggested follow-ups:\n" + "\n".join(f"- {f}" for f in follow_ups)
        if follow_ups
        else "No specific follow-ups could be generated from the available context."
    )

    return {
        "reply": reply,
        "tool_calls": state.get("tool_calls", []) + ["suggest_followups"],
    }


# ---------------------------------------------------------------------------
# Tool 5: Search Materials & Samples
# ---------------------------------------------------------------------------
def search_materials(state: AgentState) -> dict:
    """
    Searches the materials/samples catalog for items relevant to the topics
    mentioned in the user's message (simple substring match against the
    catalog; the LLM is used to pull out likely product/material keywords
    from free text first).
    """
    db: Session = state["db_session"]
    keyword_prompt = f"Text: \"{state['user_message']}\""
    keywords = _safe_llm_json(keyword_prompt, KEYWORD_SYSTEM_PROMPT).get("keywords", [])

    if not keywords:
        return {
            "reply": "I couldn't identify any product, drug, or brochure names to search for.",
            "tool_calls": state.get("tool_calls", []) + ["search_materials (no keywords)"],
        }

    materials, samples = [], []
    for kw in keywords:
        materials += db.query(models.Material).filter(models.Material.name.ilike(f"%{kw}%")).all()
        samples += db.query(models.Sample).filter(models.Sample.name.ilike(f"%{kw}%")).all()

    if not materials and not samples:
        reply = "No matching materials or samples found in the catalog for those keywords."
    else:
        mat_names = ", ".join(m.name for m in materials) or "none"
        sample_names = ", ".join(s.name for s in samples) or "none"
        reply = f"Matching materials: {mat_names}. Matching samples: {sample_names}."

    return {
        "reply": reply,
        "tool_calls": state.get("tool_calls", []) + ["search_materials"],
    }


TOOL_REGISTRY = {
    "log_interaction": log_interaction,
    "edit_interaction": edit_interaction,
    "get_hcp_history": get_hcp_history,
    "suggest_followups": suggest_followups,
    "search_materials": search_materials,
}