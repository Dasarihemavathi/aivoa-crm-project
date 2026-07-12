"""
Run with: python seed.py
Populates a few demo HCPs, materials, and samples so the app is testable
immediately after setup.
"""
from app.core.database import SessionLocal, Base, engine
from app import models

Base.metadata.create_all(bind=engine)
db = SessionLocal()

if not db.query(models.HCP).first():
    db.add_all([
        models.HCP(name="Dr. Sharma", specialty="Oncology", hospital="Apollo Hospitals"),
        models.HCP(name="Dr. Rao", specialty="Cardiology", hospital="Fortis Healthcare"),
        models.HCP(name="Dr. Iyer", specialty="Endocrinology", hospital="Manipal Hospitals"),
    ])

if not db.query(models.Material).first():
    db.add_all([
        models.Material(name="OncoBoost Phase III PDF", category="Clinical Data"),
        models.Material(name="OncoBoost Patient Brochure", category="Patient Education"),
        models.Material(name="CardioSafe Efficacy Summary", category="Clinical Data"),
    ])

if not db.query(models.Sample).first():
    db.add_all([
        models.Sample(name="OncoBoost 50mg", lot_number="LOT-2026-A1"),
        models.Sample(name="CardioSafe 10mg", lot_number="LOT-2026-B7"),
    ])

db.commit()
print("Seed complete.")
