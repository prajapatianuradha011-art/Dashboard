from fastapi import FastAPI, Depends, HTTPException, UploadFile, File
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import csv, io, json, os, base64
from email.message import EmailMessage
from .database import Base, engine, get_db
from .models import Lead, Activity, Suppression
from .schemas import LeadIn, LeadOut, DiscoverIn, ClassifyIn, EmailIn
from .services import validate_email, discover_buyers, classify_text, normalize_email
from .config import settings

@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield

app = FastAPI(title=settings.app_name, version="1.0.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory="app/static"), name="static")

@app.get("/")
def home():
    return FileResponse("app/static/index.html")

@app.get("/api/health")
def health():
    return {"status":"ok","app":settings.app_name}

@app.get("/api/leads", response_model=list[LeadOut])
def list_leads(q: str = "", status: str = "", country: str = "", db: Session = Depends(get_db)):
    stmt = select(Lead).order_by(Lead.created_at.desc())
    if q:
        like = f"%{q}%"
        stmt = stmt.where((Lead.company.ilike(like)) | (Lead.email.ilike(like)) | (Lead.city.ilike(like)))
    if status: stmt = stmt.where(Lead.status == status)
    if country: stmt = stmt.where(Lead.country.ilike(f"%{country}%"))
    return db.scalars(stmt.limit(500)).all()

@app.post("/api/leads", response_model=LeadOut)
def create_lead(data: LeadIn, db: Session = Depends(get_db)):
    email = normalize_email(data.email)
    if email:
        existing = db.scalar(select(Lead).where(Lead.email == email))
        if existing:
            raise HTTPException(409, "A lead with this email already exists.")
    lead = Lead(**data.model_dump(exclude={"email"}), email=email)
    db.add(lead); db.commit(); db.refresh(lead)
    db.add(Activity(lead_id=lead.id, kind="Lead created", detail=f"Source: {lead.source}"))
    db.commit(); db.refresh(lead)
    return lead

@app.patch("/api/leads/{lead_id}")
def update_lead(lead_id: int, data: dict, db: Session = Depends(get_db)):
    lead = db.get(Lead, lead_id)
    if not lead: raise HTTPException(404, "Lead not found")
    allowed = {"company","contact_name","title","email","phone","website","country","region","city","product","buyer_type","source","source_url","status","marketing_consent","notes"}
    for k,v in data.items():
        if k in allowed: setattr(lead, k, normalize_email(v) if k=="email" else v)
    db.commit()
    return {"updated":True}

@app.delete("/api/leads/{lead_id}")
def delete_lead(lead_id: int, db: Session = Depends(get_db)):
    lead = db.get(Lead, lead_id)
    if not lead: raise HTTPException(404, "Lead not found")
    db.delete(lead); db.commit()
    return {"deleted":True}

@app.post("/api/discover")
async def discover(data: DiscoverIn):
    query = " ".join(x for x in [data.query, data.product, data.country, "buyer importer retailer wholesaler distributor"] if x)
    return await discover_buyers(query, data.max_results)

@app.post("/api/verify/{lead_id}")
def verify_lead(lead_id: int, db: Session = Depends(get_db)):
    lead = db.get(Lead, lead_id)
    if not lead: raise HTTPException(404, "Lead not found")
    result = validate_email(lead.email)
    lead.email_valid = result["valid"]
    db.add(Activity(lead_id=lead.id, kind="Email verification", detail=result["reason"]))
    db.commit()
    return result

@app.post("/api/classify")
async def classify(data: ClassifyIn, db: Session = Depends(get_db)):
    leads = db.scalars(select(Lead).where(Lead.id.in_(data.lead_ids))).all()
    output = []
    for lead in leads:
        result = await classify_text({"company":lead.company,"website":lead.website,"notes":lead.notes,"country":lead.country,"product":lead.product}, data.provider)
        if result.get("result"):
            lead.notes = (lead.notes + "\nAI classification: " + result["result"]).strip()
            db.add(Activity(lead_id=lead.id, kind="AI classification", detail=result["provider"]))
        output.append({"lead_id":lead.id, **result})
    db.commit()
    return {"items":output}

@app.get("/api/analytics")
def analytics(db: Session = Depends(get_db)):
    total = db.scalar(select(func.count(Lead.id))) or 0
    valid = db.scalar(select(func.count(Lead.id)).where(Lead.email_valid.is_(True))) or 0
    consent = db.scalar(select(func.count(Lead.id)).where(Lead.marketing_consent.is_(True))) or 0
    status_rows = db.execute(select(Lead.status, func.count(Lead.id)).group_by(Lead.status)).all()
    country_rows = db.execute(select(Lead.country, func.count(Lead.id)).group_by(Lead.country).order_by(func.count(Lead.id).desc()).limit(8)).all()
    activity_count = db.scalar(select(func.count(Activity.id))) or 0
    return {"total_leads":total,"valid_emails":valid,"marketing_consent":consent,"activities":activity_count,
            "status":[{"label":k or "Unknown","value":v} for k,v in status_rows],
            "countries":[{"label":k or "Unknown","value":v} for k,v in country_rows]}

@app.get("/api/activities")
def activities(db: Session = Depends(get_db)):
    rows = db.scalars(select(Activity).order_by(Activity.created_at.desc()).limit(100)).all()
    return [{"id":x.id,"lead_id":x.lead_id,"kind":x.kind,"detail":x.detail,"created_at":x.created_at.isoformat()} for x in rows]

@app.post("/api/suppressions")
def suppress(data: dict, db: Session = Depends(get_db)):
    email = normalize_email(data.get("email",""))
    if not email: raise HTTPException(400,"Email required")
    if not db.scalar(select(Suppression).where(Suppression.email==email)):
        db.add(Suppression(email=email, reason=data.get("reason","Unsubscribed")))
        db.commit()
    return {"suppressed":True}

@app.post("/api/email/preview")
def email_preview(data: EmailIn, db: Session = Depends(get_db)):
    leads = db.scalars(select(Lead).where(Lead.id.in_(data.lead_ids))).all()
    blocked = []
    allowed = []
    suppressed = {x.email for x in db.scalars(select(Suppression)).all()}
    for lead in leads:
        if not lead.email_valid: blocked.append({"email":lead.email,"reason":"Email not verified"})
        elif not lead.marketing_consent: blocked.append({"email":lead.email,"reason":"No recorded marketing permission"})
        elif lead.email in suppressed: blocked.append({"email":lead.email,"reason":"Unsubscribed/suppressed"})
        else: allowed.append(lead.email)
    return {"eligible_recipients":allowed,"blocked":blocked,"note":"Preview only. Configure Gmail OAuth and review applicable laws before sending."}

@app.post("/api/email/send")
def send_email(data: EmailIn, db: Session = Depends(get_db)):
    # Safe default: do not send unless Gmail OAuth is configured and user has explicit permission.
    token_file = settings.gmail_token_file
    if not os.path.exists(token_file):
        raise HTTPException(400,"Gmail is not connected. Configure OAuth credentials and complete Gmail authorization first.")
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from google.auth.transport.requests import Request
    creds = Credentials.from_authorized_user_file(token_file, ["https://www.googleapis.com/auth/gmail.send"])
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
        with open(token_file,"w") as f: f.write(creds.to_json())
    service = build("gmail","v1",credentials=creds)
    preview = email_preview(data, db)
    sent = []
    for address in preview["eligible_recipients"]:
        msg = EmailMessage()
        msg["To"] = address; msg["Subject"] = data.subject
        msg.set_content(data.body + "\n\nIf you do not wish to receive further business updates, reply with unsubscribe.")
        raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
        result = service.users().messages().send(userId="me", body={"raw":raw}).execute()
        sent.append({"email":address,"message_id":result.get("id")})
    return {"sent":sent,"blocked":preview["blocked"]}

@app.get("/api/export.csv")
def export_csv(db: Session = Depends(get_db)):
    leads = db.scalars(select(Lead).order_by(Lead.created_at.desc())).all()
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["id","company","contact_name","title","email","phone","website","country","region","city","product","buyer_type","source","status","score","email_valid","marketing_consent","notes"])
    for x in leads:
        writer.writerow([x.id,x.company,x.contact_name,x.title,x.email,x.phone,x.website,x.country,x.region,x.city,x.product,x.buyer_type,x.source,x.status,x.score,x.email_valid,x.marketing_consent,x.notes])
    return StreamingResponse(iter([out.getvalue()]), media_type="text/csv", headers={"Content-Disposition":"attachment; filename=export_leads.csv"})

@app.post("/api/import.csv")
async def import_csv(file: UploadFile = File(...), db: Session = Depends(get_db)):
    content = (await file.read()).decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(content))
    added, skipped = 0, 0
    for row in reader:
        email = normalize_email(row.get("email",""))
        if email and db.scalar(select(Lead).where(Lead.email==email)):
            skipped += 1; continue
        if not row.get("company"): skipped += 1; continue
        fields = {k:row.get(k,"") for k in ["company","contact_name","title","email","phone","website","country","region","city","product","buyer_type","source","source_url","status","notes"]}
        fields["marketing_consent"] = str(row.get("marketing_consent","")).lower() in ("true","1","yes")
        db.add(Lead(**fields)); added += 1
    db.commit()
    return {"imported":added,"skipped":skipped}

@app.get("/api/integrations/status")
def integrations_status():
    return {
      "google_search": bool(settings.google_cse_api_key and settings.google_cse_engine_id),
      "buyer_search": "Brave Search" if settings.brave_search_api_key else "DuckDuckGo fallback (no API key)",
      "buyer_search_ready": True,
      "gemini": bool(settings.gemini_api_key),
      "openai": bool(settings.openai_api_key),
      "gmail": os.path.exists(settings.gmail_token_file),
      "message":"Set credentials in .env and restart the server to enable integrations."
    }
