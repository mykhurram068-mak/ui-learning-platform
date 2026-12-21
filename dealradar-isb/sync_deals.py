import hashlib
import json
import os
import re
import requests
from bs4 import BeautifulSoup

APPS_SCRIPT_URL = os.environ["https://script.google.com/macros/s/AKfycbyIGtX1DT6xugaOwI29gnAqLlQsrnNmhvVMrYwypg3uu7lfVqSaf5BieIASvANiKFWJ/exec"]
SYNC_SECRET = os.environ["runningTheISBDeal@2026"]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/json,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

DEAL_KEYWORDS = (
    "deal", "box", "festival", "midnight", "duo", "value", "combo",
    "feast", "bogo", "buy 1", "free", "offer", "saver", "party", "mania"
)


def make_deal_id(prefix: str, title: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:26]
    digest = hashlib.md5(title.lower().encode()).hexdigest()[:6]
    return f"{prefix}-{slug}-{digest}"


def push_to_sheet(source_key: str, deals: list[dict]):
    """Pushes ONLY live-extracted deals. Never pushes guessed or fallback data."""
    if not deals:
        print(f"[SKIP] {source_key}: 0 live deals parsed (no guessed data pushed).")
        return

    payload = {
        "secret": SYNC_SECRET,
        "sourceKey": source_key,
        "deals": deals,
    }
    res = requests.post(APPS_SCRIPT_URL, json=payload, timeout=30)
    print(f"[LIVE SYNC] {source_key} ({len(deals)} deals) -> {res.status_code}: {res.text[:160]}")


def extract_json_ld_offers(soup: BeautifulSoup) -> list[tuple[str, int]]:
    """Extracts live (name, price) pairs from standard schema.org JSON-LD blocks."""
    results = []
    for script in soup.find_all("script", type="application/ld+json"):
        if not script.string:
            continue
        try:
            data = json.loads(script.string)
            items = data if isinstance(data, list) else [data]
            for obj in items:
                if not isinstance(obj, dict):
                    continue
                graph = obj.get("@graph", [obj])
                for node in graph:
                    if not isinstance(node, dict):
                        continue
                    name = str(node.get("name", "")).strip()
                    offers = node.get("offers")
                    price = None
                    if isinstance(offers, dict):
                        price = offers.get("price") or offers.get("lowPrice")
                    elif isinstance(offers, list) and offers and isinstance(offers[0], dict):
                        price = offers[0].get("price")
                    if name and price:
                        try:
                            p_int = int(float(str(price).replace(",", "")))
                            if 100 <= p_int <= 25000:
                                results.append((name, p_int))
                        except ValueError:
                            pass
        except Exception:
            continue
    return results


# ------------------------------------------------------------------------------
# 1. KFC PAKISTAN (Strict Live Scrape Only)
# ------------------------------------------------------------------------------
def scrape_kfc_pk() -> list[dict]:
    url = "https://kfcpakistan.com"
    deals = []
    seen = set()

    try:
        resp = requests.get(url, headers=HEADERS, timeout=25)
        if resp.status_code != 200:
            print(f"[WARN] KFC returned HTTP {resp.status_code}")
            return []

        soup = BeautifulSoup(resp.text, "html.parser")
        candidates = extract_json_ld_offers(soup)

        next_data = soup.find("script", id="__NEXT_DATA__")
        if next_data and next_data.string:
            raw_json = next_data.string
            matches = re.findall(
                r'"(?:title|name)"\s*:\s*"([^"]{4,70})"[^}]{0,300}?"price"\s*:\s*(\d{3,5})',
                raw_json,
            )
            for t, p in matches:
                candidates.append((t, int(p)))

        for title, price in candidates:
            clean_title = " ".join(title.split())
            low = clean_title.lower()
            if low in seen or not any(k in low for k in DEAL_KEYWORDS):
                continue
            seen.add(low)
            deals.append({
                "id": make_deal_id("kfc", clean_title),
                "merchant": f"KFC Pakistan — {clean_title}",
                "category": "Eatery",
                "sector": "ALL",
                "area": "KFC Twin Cities (Islamabad & Rawalpindi)",
                "badge": f"Rs. {price:,}",
                "isBogo": "buy 1" in low or "bogo" in low,
                "discountValue": 20,
                "maxCap": f"Live Menu Rs. {price:,}",
                "validDays": ["ALL"],
                "terms": f"Cash: Rs. {price:,} live price on kfcpakistan.com | Card: Check bank app for extra % off.",
                "banks": ["Walk-In"],
                "mapsQuery": "KFC Islamabad Rawalpindi",
                "sourceUrl": url,
                "lat": "",
                "lng": "",
            })
    except Exception as exc:
        print(f"[ERROR] KFC live scrape failed: {exc}")
        return []

    return deals


# ------------------------------------------------------------------------------
# 2. CHEEZIOUS PAKISTAN (Strict Live Scrape Only)
# ------------------------------------------------------------------------------
def scrape_cheezious_pk() -> list[dict]:
    url = "https://cheezious.com"
    deals = []
    seen = set()

    try:
        resp = requests.get(url, headers=HEADERS, timeout=25)
        if resp.status_code != 200:
            print(f"[WARN] Cheezious returned HTTP {resp.status_code}")
            return []

        soup = BeautifulSoup(resp.text, "html.parser")
        candidates = extract_json_ld_offers(soup)

        for card in soup.select("[class*='product'], [class*='item'], [class*='card']"):
            text = " ".join(card.get_text(" ", strip=True).split())
            if not (12 <= len(text) <= 180):
                continue
            price_match = re.search(r"Rs\.?\s*([\d,]{3,6})", text, re.I)
            if not price_match:
                continue
            price = int(price_match.group(1).replace(",", ""))
            title = re.split(r"Rs\.?\s*[\d,]{3,6}", text, flags=re.I)[0].strip(" -:|•")
            if 4 <= len(title) <= 65:
                candidates.append((title, price))

        for title, price in candidates:
            clean_title = " ".join(title.split())
            low = clean_title.lower()
            if low in seen or not any(k in low for k in DEAL_KEYWORDS):
                continue
            seen.add(low)
            deals.append({
                "id": make_deal_id("cheezious", clean_title),
                "merchant": f"Cheezious — {clean_title}",
                "category": "Eatery",
                "sector": "ALL",
                "area": "Cheezious Twin Cities (Islamabad & Rawalpindi)",
                "badge": f"Rs. {price:,}",
                "isBogo": "buy 1" in low or "bogo" in low,
                "discountValue": 20,
                "maxCap": f"Live Menu Rs. {price:,}",
                "validDays": ["ALL"],
                "terms": f"Cash: Rs. {price:,} live price on cheezious.com | Card: Same official menu rate.",
                "banks": ["Walk-In"],
                "mapsQuery": "Cheezious Islamabad Rawalpindi",
                "sourceUrl": url,
                "lat": "",
                "lng": "",
            })
    except Exception as exc:
        print(f"[ERROR] Cheezious live scrape failed: {exc}")
        return []
        return deals


# ------------------------------------------------------------------------------
# 3. BROADWAY PIZZA PAKISTAN (Strict Live Scrape Only)
# ------------------------------------------------------------------------------
def scrape_broadway_pk() -> list[dict]:
    url = "https://broadwaypizza.com.pk"
    deals = []
    seen = set()

    try:
        resp = requests.get(url, headers=HEADERS, timeout=25)
        if resp.status_code != 200:
            print(f"[WARN] Broadway returned HTTP {resp.status_code}")
            return []

        soup = BeautifulSoup(resp.text, "html.parser")
        candidates = extract_json_ld_offers(soup)

        for card in soup.select("[class*='product'], [class*='deal'], [class*='card'], [class*='item']"):
            text = " ".join(card.get_text(" ", strip=True).split())
            if not (12 <= len(text) <= 180):
                continue
            price_match = re.search(r"Rs\.?\s*([\d,]{3,6})", text, re.I)
            if not price_match:
                continue
            price = int(price_match.group(1).replace(",", ""))
            title = re.split(r"Rs\.?\s*[\d,]{3,6}", text, flags=re.I)[0].strip(" -:|•")
            if 4 <= len(title) <= 65:
                candidates.append((title, price))

        for title, price in candidates:
            clean_title = " ".join(title.split())
            low = clean_title.lower()
            if low in seen or not any(k in low for k in DEAL_KEYWORDS):
                continue
            seen.add(low)
            is_bogo = "buy 1" in low or "bogo" in low
            deals.append({
                "id": make_deal_id("broadway", clean_title),
                "merchant": f"Broadway Pizza — {clean_title}",
                "category": "Eatery",
                "sector": "ALL",
                "area": "Broadway Pizza Twin Cities (Islamabad & Rawalpindi)",
                "badge": "BUY 1 GET 1" if is_bogo else f"Rs. {price:,}",
                "isBogo": is_bogo,
                "discountValue": 50 if is_bogo else 25,
                "maxCap": f"Live Menu Rs. {price:,}",
                "validDays": ["ALL"],
                "terms": f"Cash: Rs. {price:,} live offer on broadwaypizza.com.pk | Card: Same official offer.",
                "banks": ["Walk-In"],
                "mapsQuery": "Broadway Pizza Islamabad Rawalpindi",
                "sourceUrl": url,
                "lat": "",
                "lng": "",
                })
                except Exception as exc:
                    print(f"[ERROR] Broadway live scrape failed: {exc}")
                    return []
            return deals

def scrape_dominos_pk() -> list[dict]:
    url = "dominos.com.pk"
    deals = []
    seen = set()
try:
    resp = requests.get(url, headers=HEADERS, timeout=25)
    if resp.status_code != 200:
        print(f"[WARN] Domino's returned HTTP {resp.status_code}")
    return []
    soup = BeautifulSoup(resp.text, "html.parser")
    candidates = extract_json_ld_offers(soup)
    for card in soup.select("[class*='deal'], [class*='product'], [class*='card']"):text = " ".join(card.get_text(" ", strip=True).split())
        if not (12 <= len(text) <= 180):
            continue
            price_match = re.search(r"Rs.?\s*([\d,]{3,6})", text, re.I)
            if not price_match:
                continue
                price = int(price_match.group(1).replace(",", ""))
                title = re.split(r"Rs.?\s*[\d,]{3,6}", text, flags=re.I)[0].strip(" -:|•")
                if 4 <= len(title) <= 65:
                    candidates.append((title, price))
                    for title, price in candidates:clean_title = " ".join(title.split())
                        low = clean_title.lower()
                    if low in seen:
                        continue
                        seen.add(low)
                        is_bogo = "buy 1" in low or "bogo" in low
                        deals.append({
                            "id": make_deal_id("dominos", clean_title),
                            "merchant": f"Domino's PK — {clean_title}",
                            "category": "Eatery",
                            "sector": "ALL",
                            "area": "Domino's Twin Cities (Islamabad & Rawalpindi)",
                            "badge": "BUY 1 GET 1" if is_bogo else f"Rs. {price:,}",
                            "isBogo": is_bogo,
                            "discountValue": 50 if is_bogo else 25, "maxCap": f"Live Deal Rs. {price:,}",
                            "validDays": ["ALL"],
                            "terms": f"Cash: Rs. {price:,} live deal on dominos.com.pk | Card: Same official deal.",
                            "banks": ["Walk-In"],
                            "mapsQuery": "Dominos Pizza Islamabad Rawalpindi",
                            "sourceUrl": url,
                            "lat": "",
                            "lng": "",
                        })
except Exception as exc:
    print(f"[ERROR] Domino's live scrape failed: {exc}")
    return []
return deals

if name == "main":
    push_to_sheet("KFC_LIVE", scrape_kfc_pk())
    push_to_sheet("CHEEZIOUS_LIVE", scrape_cheezious_pk())
    push_to_sheet("BROADWAY_LIVE", scrape_broadway_pk())
    push_to_sheet("DOMINOS_LIVE", scrape_dominos_pk())
