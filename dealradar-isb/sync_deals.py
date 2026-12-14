import os
import re
import json
import hashlib
import requests
from bs4 import BeautifulSoup

APPS_SCRIPT_URL = os.environ.get("APPS_SCRIPT_URL", "https://script.google.com/macros/s/AKfycbyIGtX1DT6xugaOwI29gnAqLlQsrnNmhvVMrYwypg3uu7lfVqSaf5BieIASvANiKFWJ/exec")
SYNC_SECRET = os.environ.get("SYNC_SECRET", "runningTheISBDeal@2026")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36"
}


def make_deal_id(prefix: str, title: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:32]
    digest = hashlib.md5(title.encode("utf-8")).hexdigest()[:6]
    return f"{prefix}-{slug}-{digest}"


def fetch_kfc_pakistan_deals() -> list[dict]:
    """
    Fetches live deals from KFC Pakistan's official promotions/menu page.
    If KFC changes HTML structure, safely returns [] so existing deals aren't wiped.
    """
    url = "https://www.kfcpakistan.com/"
    deals = []
    try:
        resp = requests.get(url, headers=HEADERS, timeout=20)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")

        # Look for deal/promo cards or JSON-LD / Next.js data payloads
        next_data = soup.find("script", id="__NEXT_DATA__")
        if next_data and next_data.string:
            raw = json.loads(next_data.string)
            text_blob = json.dumps(raw)
            # Extract promo titles & prices if embedded in page state
            matches = re.findall(r'"title"\s*:\s*"([^"]+Deal[^"]*|[^"]+Box[^"]*|[^"]+Festival[^"]*)"', text_blob, re.I)
            seen = set()
            for title in matches:
                clean_title = title.strip()
                if clean_title.lower() in seen or len(clean_title) < 4:
                    continue
                seen.add(clean_title.lower())
                deals.append({
                    "id": make_deal_id("kfc", clean_title),
                    "merchant": f"KFC Pakistan — {clean_title}",
                    "category": "Eatery",
                    "sector": "ALL",
                    "area": "All Islamabad Branches (F-7, F-10, I-8, G-11, Centaurus)",
                    "badge": "OFFICIAL DEAL",
                    "isBogo": "bogo" in clean_title.lower() or "1+1" in clean_title.lower(),
                    "discountValue": 25,
                    "maxCap": "Official App/Dine-In Promo",
                    "validDays": ["ALL"],
                    "terms": f"Live official KFC Pakistan offer: {clean_title}. Verify branch availability on official site.",
                    "banks": ["Walk-In"],
                    "mapsQuery": "KFC Islamabad",
                    "sourceUrl": "https://www.kfcpakistan.com/"
                })
    except Exception as exc:
        print(f"[WARN] KFC fetch failed: {exc}")

    return deals


def push_to_sheet(source_key: str, deals: list[dict]):
    if not deals:
        print(f"[SKIP] No deals parsed for {source_key}; skipping auto-kill safety check.")
        return

    payload = {
        "secret": SYNC_SECRET,
        "sourceKey": source_key,
        "deals": deals
    }
    res = requests.post(APPS_SCRIPT_URL, json=payload, timeout=25)
    print(f"[SYNC] {source_key} -> {res.status_code}: {res.text}")


if __name__ == "__main__":
    kfc_deals = fetch_kfc_pakistan_deals()
    push_to_sheet("KFC_PK", kfc_deals)
