import re, socket
from urllib.parse import urlparse, urljoin

def normalize_search_url(value: str) -> str:
    """Return a safe absolute HTTP(S) URL for a public-web search result.

    DuckDuckGo may return relative tracking URLs such as /go/v1/<token>.
    Those must be resolved against DuckDuckGo, not against this application.
    Unknown relative paths and non-web schemes are rejected.
    """
    raw = str(value or "").strip()
    if not raw:
        return ""
    if raw.startswith("//"):
        raw = "https:" + raw
    parsed = urlparse(raw)
    if parsed.scheme:
        return raw if parsed.scheme.lower() in ("http", "https") and parsed.netloc else ""
    if raw.startswith(("/go/v1/", "/l/")):
        return urljoin("https://duckduckgo.com", raw)
    # Some search providers return a bare domain instead of a full URL.
    if not raw.startswith("/") and "." in raw.split("/", 1)[0]:
        candidate = "https://" + raw
        parsed_candidate = urlparse(candidate)
        if parsed_candidate.netloc:
            return candidate
    return ""
import httpx
from sqlalchemy import select
from .config import settings
from .models import Suppression

def normalize_email(value: str) -> str:
    return (value or "").strip().lower()

def validate_email(email: str, check_dns: bool = True):
    email = normalize_email(email)
    if not email or len(email) > 320 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return {"valid": False, "reason": "Invalid email format"}
    domain = email.rsplit("@", 1)[1]
    if check_dns:
        try:
            import dns.resolver
            answers = dns.resolver.resolve(domain, "MX")
            if not answers:
                return {"valid": False, "reason": "No MX records"}
        except ImportError:
            return {"valid": True, "reason": "Format valid; DNS check unavailable"}
        except Exception:
            return {"valid": False, "reason": "Domain MX lookup failed"}
    return {"valid": True, "reason": "Format valid; deliverability not guaranteed"}

async def discover_buyers(query: str, max_results: int = 10):
    """Search for public business prospects.

    Priority: Brave Search API (if configured), then DDGS/DuckDuckGo as a
    no-key development fallback. Results are prospects, not verified buyers.
    """
    limit = min(max(int(max_results or 10), 1), 20)

    if settings.brave_search_api_key:
        params = {"q": query, "count": limit, "safesearch": "moderate"}
        headers = {
            "Accept": "application/json",
            "X-Subscription-Token": settings.brave_search_api_key,
        }
        async with httpx.AsyncClient(timeout=25) as client:
            response = await client.get(
                "https://api.search.brave.com/res/v1/web/search",
                params=params,
                headers=headers,
            )
            response.raise_for_status()
            data = response.json()
        results = []
        for item in data.get("web", {}).get("results", [])[:limit]:
            url = normalize_search_url(item.get("url", ""))
            results.append({
                "company": item.get("title", ""),
                "website": url,
                "source_url": url,
                "notes": item.get("description", ""),
                "source": "Brave Search",
            })
        return {"configured": True, "provider": "Brave Search", "results": results,
                "message": f"Found {len(results)} public web results with Brave Search. Review each business before saving; search results do not prove it imports or buys singing bowls."}

    # DDGS uses public DuckDuckGo search results and needs no API key. It can
    # be rate-limited by the provider, so errors are reported clearly and the
    # optional Brave key remains the recommended production integration.
    try:
        from ddgs import DDGS
        import asyncio

        def run_search():
            with DDGS(timeout=15) as ddgs:
                return list(ddgs.text(query, max_results=limit, backend="auto"))

        raw_results = await asyncio.to_thread(run_search)
        results = []
        for item in raw_results[:limit]:
            url = normalize_search_url(item.get("href") or item.get("url") or "")
            results.append({
                "company": item.get("title", ""),
                "website": url,
                "source_url": url,
                "notes": item.get("body", ""),
                "source": "DuckDuckGo web search",
            })
        return {"configured": True, "provider": "DuckDuckGo", "results": results,
                "message": f"Found {len(results)} public web results using the no-key DuckDuckGo fallback. Results are unverified prospects; review business fit and contact details before saving."}
    except Exception as exc:
        return {"configured": False, "provider": None, "results": [],
                "message": "Live search could not complete. DuckDuckGo may be rate-limiting this connection. Try again later or add BRAVE_SEARCH_API_KEY in .env. Details: " + str(exc)[:240]}

async def classify_text(payload: dict, provider: str = "auto"):
    prompt = (
        "Classify this prospective export buyer. Return concise JSON with buyer_type "
        "(Importer, Wholesaler, Retailer, Distributor, Wellness Store, Other), "
        "relevance_score from 0 to 100, rationale, and recommended_next_step. "
        "Do not invent facts; use Unknown when information is insufficient. Data: "
        + str(payload)
    )
    providers = ["gemini", "openai"] if provider == "auto" else [provider]
    errors = []
    for p in providers:
        try:
            if p == "gemini" and settings.gemini_api_key:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}:generateContent"
                async with httpx.AsyncClient(timeout=30) as client:
                    r = await client.post(url, params={"key": settings.gemini_api_key},
                        json={"contents":[{"parts":[{"text":prompt}]}]})
                    r.raise_for_status()
                    txt = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                return {"provider":"Gemini", "result":txt}
            if p == "openai" and settings.openai_api_key:
                async with httpx.AsyncClient(timeout=30) as client:
                    r = await client.post("https://api.openai.com/v1/chat/completions",
                        headers={"Authorization":f"Bearer {settings.openai_api_key}"},
                        json={"model":settings.openai_model,"messages":[{"role":"user","content":prompt}]})
                    r.raise_for_status()
                    txt = r.json()["choices"][0]["message"]["content"]
                return {"provider":"OpenAI", "result":txt}
        except Exception as e:
            errors.append(f"{p}: {str(e)}")
    return {"provider":None, "result":None, "message":"No configured AI provider succeeded.", "errors":errors}
