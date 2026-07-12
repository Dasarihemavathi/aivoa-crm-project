from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app import models, schemas
from app.core.database import get_db
from app.agent.graph import agent_executor

router = APIRouter()


# ---------------------------------------------------------------------------
# HCPs
# ---------------------------------------------------------------------------
@router.get("/hcps", response_model=list[schemas.HCPOut])
def list_hcps(q: str | None = None, db: Session = Depends(get_db)):
    query = db.query(models.HCP)
    if q:
        query = query.filter(models.HCP.name.ilike(f"%{q}%"))
    return query.order_by(models.HCP.name).all()


@router.post("/hcps", response_model=schemas.HCPOut)
def create_hcp(payload: schemas.HCPCreate, db: Session = Depends(get_db)):
    hcp = models.HCP(**payload.model_dump())
    db.add(hcp)
    db.commit()
    db.refresh(hcp)
    return hcp


# ---------------------------------------------------------------------------
# Interactions (structured-form path)
# ---------------------------------------------------------------------------
@router.get("/interactions", response_model=list[schemas.InteractionOut])
def list_interactions(hcp_id: str | None = None, db: Session = Depends(get_db)):
    query = db.query(models.Interaction)
    if hcp_id:
        query = query.filter_by(hcp_id=hcp_id)
    return query.order_by(models.Interaction.interaction_datetime.desc()).all()


@router.post("/interactions", response_model=schemas.InteractionOut)
def create_interaction(payload: schemas.InteractionCreate, db: Session = Depends(get_db)):
    hcp = db.query(models.HCP).filter_by(id=payload.hcp_id).first()
    if not hcp:
        raise HTTPException(404, "HCP not found")

    data = payload.model_dump(exclude={"material_ids", "sample_ids"})
    interaction = models.Interaction(**data)

    if payload.material_ids:
        interaction.materials = db.query(models.Material).filter(
            models.Material.id.in_(payload.material_ids)
        ).all()
    if payload.sample_ids:
        interaction.samples = db.query(models.Sample).filter(
            models.Sample.id.in_(payload.sample_ids)
        ).all()

    db.add(interaction)
    db.commit()
    db.refresh(interaction)
    return interaction


@router.patch("/interactions/{interaction_id}", response_model=schemas.InteractionOut)
def update_interaction(interaction_id: str, payload: schemas.InteractionUpdate, db: Session = Depends(get_db)):
    interaction = db.query(models.Interaction).filter_by(id=interaction_id).first()
    if not interaction:
        raise HTTPException(404, "Interaction not found")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(interaction, field, value)

    db.commit()
    db.refresh(interaction)
    return interaction


# ---------------------------------------------------------------------------
# Conversational path -> LangGraph agent
# ---------------------------------------------------------------------------
@router.post("/chat", response_model=schemas.ChatResponse)
def chat_with_agent(payload: schemas.ChatRequest, db: Session = Depends(get_db)):
    initial_state = {
        "user_message": payload.message,
        "thread_id": payload.thread_id,
        "hcp_id": payload.hcp_id,
        "tool_calls": [],
        "db_session": db,
    }

    result = agent_executor.invoke(initial_state)

    interaction_out = None
    if result.get("interaction_id"):
        interaction = db.query(models.Interaction).filter_by(id=result["interaction_id"]).first()
        if interaction:
            interaction_out = schemas.InteractionOut.model_validate(interaction)

    return schemas.ChatResponse(
        reply=result.get("reply", ""),
        tool_calls=result.get("tool_calls", []),
        interaction=interaction_out,
    )
