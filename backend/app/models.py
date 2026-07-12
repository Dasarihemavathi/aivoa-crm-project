"""
ORM models for the HCP (Healthcare Professional) CRM module.
"""
import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    Column, String, DateTime, ForeignKey, Text, Enum, Table
)
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID as PG_UUID

from app.core.database import Base


def gen_uuid():
    return str(uuid.uuid4())


class SentimentEnum(str, enum.Enum):
    positive = "positive"
    neutral = "neutral"
    negative = "negative"


class InteractionTypeEnum(str, enum.Enum):
    meeting = "Meeting"
    call = "Call"
    email = "Email"
    conference = "Conference"
    sample_drop = "Sample Drop"


# many-to-many: interaction <-> materials shared
interaction_materials = Table(
    "interaction_materials",
    Base.metadata,
    Column("interaction_id", String(36), ForeignKey("interactions.id")),
    Column("material_id", String(36), ForeignKey("materials.id")),
)

# many-to-many: interaction <-> samples distributed
interaction_samples = Table(
    "interaction_samples",
    Base.metadata,
    Column("interaction_id", String(36), ForeignKey("interactions.id")),
    Column("sample_id", String(36), ForeignKey("samples.id")),
)


class HCP(Base):
    """A Healthcare Professional (doctor) that a field rep engages with."""
    __tablename__ = "hcps"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    name = Column(String(255), nullable=False)
    specialty = Column(String(255))
    hospital = Column(String(255))
    email = Column(String(255))
    phone = Column(String(50))
    created_at = Column(DateTime, default=datetime.utcnow)

    interactions = relationship("Interaction", back_populates="hcp", cascade="all, delete-orphan")


class Material(Base):
    """Marketing / clinical collateral (brochures, leave-behinds, PDFs)."""
    __tablename__ = "materials"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    name = Column(String(255), nullable=False)
    category = Column(String(100))


class Sample(Base):
    """Drug / product sample that can be distributed to an HCP."""
    __tablename__ = "samples"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    name = Column(String(255), nullable=False)
    lot_number = Column(String(100))


class Interaction(Base):
    """A single logged interaction between a rep and an HCP."""
    __tablename__ = "interactions"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    hcp_id = Column(String(36), ForeignKey("hcps.id"), nullable=False)

    interaction_type = Column(Enum(InteractionTypeEnum), default=InteractionTypeEnum.meeting)
    interaction_datetime = Column(DateTime, default=datetime.utcnow)
    attendees = Column(String(500))
    topics_discussed = Column(Text)
    sentiment = Column(Enum(SentimentEnum), default=SentimentEnum.neutral)
    outcomes = Column(Text)
    follow_up_actions = Column(Text)

    # raw text the rep typed/spoke, kept for audit + re-summarization
    raw_input_text = Column(Text)
    # structured JSON-ish summary produced by the LLM (stored as text)
    ai_summary = Column(Text)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    hcp = relationship("HCP", back_populates="interactions")
    materials = relationship("Material", secondary=interaction_materials)
    samples = relationship("Sample", secondary=interaction_samples)
