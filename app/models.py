from sqlalchemy import String, Integer, Boolean, DateTime, Text, Float
from sqlalchemy.orm import Mapped, mapped_column
from datetime import datetime, timezone
from .database import Base

def utcnow():
    return datetime.now(timezone.utc)

class Lead(Base):
    __tablename__ = "leads"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    company: Mapped[str] = mapped_column(String(240), index=True)
    contact_name: Mapped[str] = mapped_column(String(180), default="")
    title: Mapped[str] = mapped_column(String(180), default="")
    email: Mapped[str] = mapped_column(String(320), default="", index=True)
    phone: Mapped[str] = mapped_column(String(80), default="")
    website: Mapped[str] = mapped_column(String(500), default="")
    country: Mapped[str] = mapped_column(String(100), default="")
    region: Mapped[str] = mapped_column(String(120), default="")
    city: Mapped[str] = mapped_column(String(120), default="")
    product: Mapped[str] = mapped_column(String(180), default="Singing Bowls")
    buyer_type: Mapped[str] = mapped_column(String(80), default="Unclassified")
    source: Mapped[str] = mapped_column(String(120), default="Manual")
    source_url: Mapped[str] = mapped_column(String(700), default="")
    status: Mapped[str] = mapped_column(String(60), default="New")
    score: Mapped[float] = mapped_column(Float, default=0)
    email_valid: Mapped[bool] = mapped_column(Boolean, default=False)
    marketing_consent: Mapped[bool] = mapped_column(Boolean, default=False)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

class Activity(Base):
    __tablename__ = "activities"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    lead_id: Mapped[int] = mapped_column(Integer, index=True)
    kind: Mapped[str] = mapped_column(String(80))
    detail: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

class Suppression(Base):
    __tablename__ = "suppressions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    reason: Mapped[str] = mapped_column(String(240), default="Unsubscribed")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
