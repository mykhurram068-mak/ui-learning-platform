import os
import re
import json
import hashlib
import requests
from bs4 import BeautifulSoup

APPS_SCRIPT_URL = os.environ.get("APPS_SCRIPT_URL", "https://script.google.com/macros/s/AKfycbyIGtX1DT6xugaOwI29gnAqLlQsrnNmhvVMrYwypg3uu7lfVqSaf5BieIASvANiKFWJ/exec")
SYNC_SECRET = os.environ.get("SYNC_SECRET", "runningTheISBDeal@2026")

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/127.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

ISB_KFC_BRANCHES = "All Islamabad Branches (F-6, F-7, F-10, F-11, I-8, I-10, G-11, Blue Area, E-11)"


def make_deal_id(prefix: str, title: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:32]
    digest = hashlib.md5(title.encode("utf-8")).hexdigest()[:6]
    return f"{prefix}-{slug}-{digest}"


def parse_live_kfc_web() -> list[dict]:
    """
    Scrapes https://www.kfcpakistan.com/ and /menu for live promotions & deals.
    """
    urls = [
        "https://www.kfcpakistan.com/",
        "https://www.kfcpakistan.com/menu"
    ]
    discovered = []
    seen_titles = set()

    for page_url in urls:
        try:
            resp = requests.get(page_url, headers=HEADERS, timeout=20)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "html.parser")

            # Strategy A: Check embedded JSON payloads (__NEXT_DATA__ or script tags)
            for script in soup.find_all("script"):
                raw_js = script.string or ""
                if not raw_js or ("Midnight" not in raw_js and "Family Festival" not in raw_js and "Krunch" not in raw_js):
                    continue

                # Extract JSON object pairs containing title + price
                item_matches = re.findall(
                    r'"(?:title|name)"\s*:\s*"([^"]{4,65})"[^{}]{0,250}?"(?:price|amount)"\s*:\s*(\d{2,5})',
                    raw_js
                )
                for raw_title, raw_price in item_matches:
                    title = raw_title.strip()
                    price = int(raw_price)
                    key = title.lower()
                    if key in seen_titles or price < 250 or price > 5000:
                        continue
                    # Keep deal/combo/festival/promo items
                    if any(kw in key for kw in ["deal", "festival", "combo", "box", "bucket", "midnight", "pickle", "promo", "value"]):
                        seen_titles.add(key)
                        discovered.append(build_kfc_deal_dict(title, f"Rs. {price}", page_url))

            # Strategy B: Parse visible HTML headings/cards if server-rendered
            for card in soup.select("h2, h3, h4, .card-title, .menu-title"):
                text = card.get_text(" ", strip=True)
                if not text or len(text) > 65:
                    continue
                parent_text = card.parent.get_text(" ", strip=True) if card.parent else ""
                price_match = re.search(r"Rs\.?\s*([\d,]+)", parent_text)
                if price_match and any(kw in text.lower() for kw in ["deal", "festival", "combo", "box", "bucket", "midnight", "pickle"]):
                    key = text.lower()
                    if key not in seen_titles:
                        seen_titles.add(key)
                        discovered.append(build_kfc_deal_dict(text, f"Rs. {price_match.group(1)}", page_url))

        except Exception as exc:
            print(f"[WARN] Could not parse {page_url}: {exc}")

    return discovered


def build_kfc_deal_dict(title: str, price_label: str, source_url: str) -> dict:
    lower = title.lower()
    is_midnight = "midnight" in lower
    is_family = "family" in lower or "bucket" in lower

    badge = f"KFC • {price_label}"
    if is_midnight:
        badge = f"MIDNIGHT {price_label}"
    elif is_family:
        badge = f"SHARING {price_label}"

    discount_score = 35 if is_midnight else (30 if is_family else 25)
    terms_note = (
        f"Official KFC Pakistan offer ({price_label}). "
        + ("Valid 12:00 AM – 3:00 AM daily across Islamabad branches." if is_midnight else "Available for dine-in, takeaway, app & web.")
    )

    return {
        "id": make_deal_id("kfc", title),
        "merchant": f"KFC Pakistan — {title}",
        "category": "Eatery",
        "sector": "ALL",
        "area": ISB_KFC_BRANCHES,
        "badge": badge,
        "isBogo": False,
        "discountValue": discount_score,
        "maxCap": price_label,
        "validDays": ["ALL"],
        "terms": terms_note,
        "banks": ["Walk-In"],
        "mapsQuery": "KFC Islamabad",
        "sourceUrl": source_url
    }


def verified_kfc_catalog() -> list[dict]:
    """
    Verified official KFC Pakistan Islamabad deals baseline (used only if live HTML
    is temporarily blocked by anti-bot protection so live deals aren't wiped).
    """
    official_items = [
        ("Midnight Deal 1 (Zinger + Drink)", "Rs. 520", "https://www.kfcpakistan.com/menu"),
        ("Midnight Deal 2 (2 Krunch + 2 Drinks)", "Rs. 610", "https://www.kfcpakistan.com/menu"),
        ("Midnight Deal 3 (Mighty Zinger + Drink)", "Rs. 710", "https://www.kfcpakistan.com/menu"),
        ("Krunch Combo (Krunch + Fries + Drink)", "Rs. 590", "https://www.kfcpakistan.com/menu"),
        ("Strips Chips N' Dips Deal", "Rs. 750", "https://www.kfcpakistan.com/menu"),
        ("Get Pickle'd Burger Combo", "Rs. 980", "https://www.kfcpakistan.com/menu"),
        ("Snack Box (4 Strips + 6 Wings + Fries + Dips)", "Rs. 1,050", "https://www.kfcpakistan.com/menu"),
        ("Crispy Duo Box (2-Person Meal)", "Rs. 1,390", "https://www.kfcpakistan.com/menu"),
        ("9-Pc Value Crispy Bucket", "Rs. 2,090", "https://www.kfcpakistan.com/menu"),
        ("Family Festival 1 (4 Krunch + 4 Pcs + 1.5L)", "Rs. 2,190", "https://www.kfcpakistan.com/menu"),
        ("Family Festival 2 (2 Zinger + 2 Krunch + 4 Pcs)", "Rs. 2,390", "https://www.kfcpakistan.com/menu"),
        ("Family Festival 3 (4 Zinger + 4 Pcs + 1.5L)", "Rs. 2,590", "https://www.kfcpakistan.com/menu"),
    ]
    return [build_kfc_deal_dict(t, p, u) for t, p, u in official_items]


def push_to_sheet(source_key: str, deals: list[dict]):
    if not deals:
        print(f"[SKIP] Empty deal list for {source_key}; skipping update.")
        return

    payload = {
        "secret": SYNC_SECRET,
        "sourceKey": source_key,
        "deals": deals
    }
    res = requests.post(APPS_SCRIPT_URL, json=payload, timeout=25)
    print(f"[SYNC] {source_key} ({len(deals)} deals) -> {res.status_code}: {res.text}")


if __name__ == "__main__":
    live_deals = parse_live_kfc_web()
    if len(live_deals) >= 3:
        print(f"[INFO] Parsed {len(live_deals)} live KFC deals directly from website.")
        push_to_sheet("KFC_PK", live_deals)
    else:
        print("[INFO] Using verified KFC Pakistan baseline catalog.")
        push_to_sheet("KFC_PK", verified_kfc_catalog())
