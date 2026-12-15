# Export Intelligence

A starter full-stack web application for global export buyer discovery, lead management, AI classification, email verification, CRM, compliant Gmail outreach and analytics.

## Included

- FastAPI backend with SQLite by default (PostgreSQL supported via `DATABASE_URL`)
- Responsive web dashboard
- Lead CRUD, duplicate-email prevention, CSV import/export
- DuckDuckGo no-key fallback and optional Brave Search API integration
- Gemini and OpenAI classification integrations
- Email format + optional DNS MX validation
- Gmail API send integration scaffold with OAuth token requirement
- Consent, verified-email and suppression checks before sending
- CRM activity log and country/status analytics

## Run locally

Requires Python 3.10+.

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

Open http://localhost:8000. API docs: http://localhost:8000/docs.

Windows PowerShell copy command:
```powershell
Copy-Item .env.example .env
```

## Configure integrations

Edit `.env`, then restart the server.

### Google buyer discovery
Optional production search: create a Brave Search API key. Set:
- `GOOGLE_CSE_API_KEY`
- `GOOGLE_CSE_ENGINE_ID`

Search returns web results for human review. It does not scrape LinkedIn or bypass platform restrictions. Confirm buyer relevance and source before saving.

### AI classification
Set `GEMINI_API_KEY` and/or `OPENAI_API_KEY`. The app tries Gemini then OpenAI when provider is `auto`. Do not expose keys in frontend code.

### Gmail
Configure Google OAuth credentials with the Gmail API enabled and a consent screen. This starter expects a user-authorized `gmail_token.json` containing the `https://www.googleapis.com/auth/gmail.send` scope at the configured `GMAIL_TOKEN_FILE` path. A complete OAuth consent/callback user interface is a deployment hardening task; do not place service-account or personal credentials in the browser.

## Important safeguards and limitations

- Email format/MX validation is not proof of mailbox existence or deliverability.
- Sending is blocked unless a lead has a verified email and `marketing_consent=true`, and is not on the suppression list.
- Only contact people where you have a lawful basis to do so. Follow applicable anti-spam/privacy laws (including relevant country-specific requirements), honor opt-outs promptly, identify the sender and provide a valid unsubscribe route.
- The initial email composer is plain text. Add a reviewed product PDF attachment workflow before production.
- The app has no user authentication/role system yet. Do not expose it publicly until authentication, HTTPS, CSRF/rate limiting, audit controls, secure secrets storage and backups are added.
- Search API availability, quotas and terms vary. No live leads are bundled; analytics start at zero and reflect only data you add.
- Buyer discovery is not a substitute for export compliance, customs, sanctions screening, product standards, shipping, insurance or payment due diligence.

## Production recommendations

1. Use managed PostgreSQL and Alembic migrations.
2. Add authentication (OAuth/SSO), role-based permissions and tenant isolation.
3. Add background jobs for discovery, verification and campaign scheduling.
4. Add per-country marketing policy checks, unsubscribe links and suppression sync.
5. Add product catalogue/document storage with malware scanning.
6. Add structured AI outputs with JSON schema validation and human approval.
7. Add monitoring, backups, rate limits and encrypted secret storage.


## Buyer discovery search
Buyer discovery now works without Google CSE credentials using the DuckDuckGo fallback (`ddgs` package). For a more reliable production search service, create a Brave Search API key and set `BRAVE_SEARCH_API_KEY` in `.env`. Search results are public-web prospects only: verify that each business is a relevant buyer and independently confirm contact details before outreach. Search providers may apply rate limits.


### Search result link fix

DuckDuckGo may return relative tracking links such as `/go/v1/...`. The backend now resolves these against `https://duckduckgo.com` before returning results, and the frontend only renders absolute HTTP(S) links. This prevents the dashboard from opening a nonexistent local `/go/v1/...` route. Restart the server and run a fresh buyer search after updating.
