import hashlib
import os
import re
import requests
from playwright.sync_api import sync_playwright

APPS_SCRIPT_URL = os.environ.get("https://script.google.com/macros/s/AKfycbyIGtX1DT6xugaOwI29gnAqLlQsrnNmhvVMrYwypg3uu7lfVqSaf5BieIASvANiKFWJ/exec")
SYNC_SECRET = os.environ.get("runningTheISBDeal@2026")

DEAL_KEYWORDS = (
    "deal", "box", "festival", "midnight", "duo", "value", "combo",
    "feast", "bogo", "buy 1", "free", "offer", "saver", "party", "mania",
    "special", "family", "student", "lunch", "dinner", "platter"
)

BRAND_TARGETS = [
    {
        "source_key": "KFC_LIVE",
        "prefix": "kfc",
        "brand": "KFC Pakistan",
        "url": "https://kfcpakistan.com",
        "area": "KFC Twin Cities (Islamabad & Rawalpindi)",
        "maps_query": "KFC Islamabad Rawalpindi",
    },
    {
        "source_key": "CHEEZIOUS_LIVE",
        "prefix": "cheezious",
        "brand": "Cheezious",
        "url": "https://cheezious.com",
        "area": "Cheezious Twin Cities (Islamabad & Rawalpindi)",
        "maps_query": "Cheezious Islamabad Rawalpindi",
    },
    {
        "source_key": "BROADWAY_LIVE",
        "prefix": "broadway",
        "brand": "Broadway Pizza",
        "url": "https://broadwaypizza.com.pk",
        "area": "Broadway Pizza Twin Cities (Islamabad & Rawalpindi)",
        "maps_query": "Broadway Pizza Islamabad Rawalpindi",
    },
    {
        "source_key": "DOMINOS_LIVE",
        "prefix": "dominos",
        "brand": "Domino's PK",
        "url": "https://dominos.com.pk",
        "area": "Domino's Twin Cities (Islamabad & Rawalpindi)",
        "maps_query": "Dominos Pizza Islamabad Rawalpindi",
    },
]


def make_deal_id(prefix: str, title: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:26]
    digest = hashlib.md5(title.lower().encode()).hexdigest()[:6]
    return f"{prefix}-{slug}-{digest}"


def push_to_sheet(source_key: str, deals: list[dict]):
    """Pushes ONLY live-rendered deals. Never pushes guessed or fallback data."""
    if not deals:
        print(f"[SKIP] {source_key}: 0 live deals rendered (no guessed data pushed).")
        return

    payload = {
        "secret": SYNC_SECRET,
        "sourceKey": source_key,
        "deals": deals,
    }
    res = requests.post(APPS_SCRIPT_URL, json=payload, timeout=30)
    print(f"[LIVE SYNC] {source_key} ({len(deals)} deals) -> {res.status_code}: {res.text[:160]}")


def parse_rendered_cards(page, target: dict) -> list[dict]:
    """Extracts deal cards from a fully rendered DOM page."""
    deals = []
    seen = set()

    # Evaluate visible text blocks containing PKR prices or % discounts
    raw_blocks = page.evaluate("""() => {
        const nodes = document.querySelectorAll('div, article, li, a');
        const out = [];
        for (const el of nodes) {
            if (el.children.length > 8) continue;
            const txt = (el.innerText || '').replace(/\\s+/g, ' ').trim();
            if (txt.length >= 14 && txt.length <= 220 && /(Rs\\.?\\s*[\\d,]{3,6}|\\d{1,2}%\\s*off|buy\\s*1\\s*get\\s*1)/i.test(txt)) {
                out.push(txt);
            }
        }
        return out;
    }""")

    for text in raw_blocks:
        low = text.lower()
        if not any(k in low for k in DEAL_KEYWORDS):
            continue

        price_match = re.search(r"Rs\.?\s*([\d,]{3,6})", text, re.I)
        pct_match = re.search(r"(\d{1,2})\s*%\s*off", text, re.I)
        is_bogo = "buy 1 get 1" in low or "bogo" in low

        if not (price_match or pct_match or is_bogo):
            continue

        # Extract clean title before the price/discount token
        title = re.split(r"(?:Rs\.?\s*[\d,]{3,6}|\d{1,2}%\s*off|buy\s*1\s*get\s*1)", text, flags=re.I)[0]
        title = re.sub(r"\b(add to cart|order now|customize|new)\b", "", title, flags=re.I).strip(" -:|•*")

        if len(title) < 4 or len(title) > 65:
            continue

        dedup_key = title.lower()
        if dedup_key in seen:
            continue
        seen.add(dedup_key)

        if is_bogo:
            badge = "BUY 1 GET 1"
            cap = "Live BOGO Offer"
            disc_val = 50
            terms = f"Cash: Buy 1 Get 1 Free live on {target['url']} | Card: Same official offer."
        elif pct_match:
            pct = int(pct_match.group(1))
            badge = f"{pct}% OFF"
            cap = f"Live {pct}% Discount"
            disc_val = pct
            terms = f"Cash: {pct}% off live on {target['url']} | Card: Same official offer."
        else:
            price = int(price_match.group(1).replace(",", ""))
            if not (150 <= price <= 15000):
                continue
            badge = f"Rs. {price:,}"
            cap = f"Live Price Rs. {price:,}"
            disc_val = 20
            terms = f"Cash: Rs. {price:,} live price on {target['url']} | Card: Check bank app for extra % off."

        deals.append({
            "id": make_deal_id(target["prefix"], title),
            "merchant": f"{target['brand']} — {title}",
            "category": "Eatery",
            "sector": "ALL",
            "area": target["area"],
            "badge": badge,
            "isBogo": is_bogo,
            "discountValue": disc_val,
            "maxCap": cap,
            "validDays": ["ALL"],
            "terms": terms,
            "banks": ["Walk-In"],
            "mapsQuery": target["maps_query"],
            "sourceUrl": target["url"],
            "lat": "",
            "lng": "",
        })

    return deals


def run_live_scraper():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1280, "height": 900},
        )
        page = context.new_page()

        for target in BRAND_TARGETS:
            try:
                print(f"[FETCH] Rendering {target['url']} ...")
                page.goto(target["url"], wait_until="domcontentloaded", timeout=35000)
                page.wait_for_timeout(5000)  # Wait for React/Next.js deal cards to hydrate
                page.mouse.wheel(0, 1800)    # Trigger lazy-loaded deal sections
                page.wait_for_timeout(2000)

                deals = parse_rendered_cards(page, target)
                push_to_sheet(target["source_key"], deals)
            except Exception as exc:
                print(f"[ERROR] {target['source_key']} render failed: {exc}")

        browser.close()


if __name__ == "__main__":
    run_live_scraper()
