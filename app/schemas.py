from pydantic import BaseModel, EmailStr, ConfigDict
from typing import Optional

class LeadIn(BaseModel):
    company: str
    contact_name: str = ""
    title: str = ""
    email: str = ""
    phone: str = ""
    website: str = ""
    country: str = ""
    region: str = ""
    city: str = ""
    product: str = "Singing Bowls"
    buyer_type: str = "Unclassified"
    source: str = "Manual"
    source_url: str = ""
    status: str = "New"
    marketing_consent: bool = False
    notes: str = ""

class LeadOut(LeadIn):
    id: int
    score: float
    email_valid: bool
    model_config = ConfigDict(from_attributes=True)

class ClassifyIn(BaseModel):
    lead_ids: list[int] = []
    provider: str = "auto"

class DiscoverIn(BaseModel):
    query: str = ""
    country: str = ""
    region: str = ""
    product: str = ""
    max_results: int = 10

class EmailIn(BaseModel):
    lead_ids: list[int]
    subject: str
    body: str
