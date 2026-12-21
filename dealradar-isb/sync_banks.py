import hashlib
import json
import os
import re
import requests
from bs4 import BeautifulSoup

APPS_SCRIPT_URL = os.environ.get("https://script.google.com/macros/s/AKfycbyIGtX1DT6xugaOwI29gnAqLlQsrnNmhvVMrYwypg3uu7lfVqSaf5BieIASvANiKFWJ/exec")
SYNC_SECRET = os.environ.get("runningTheISBDeal@2026")

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/html, */*",
    "Accept-Language": "en-US,en;q=0.9",
}

TWIN_CITY_AREAS = {
    "Bahria Town": (33.5222, 73.1118),
    "DHA": (33.5351, 73.1369),
    "Giga Mall": (33.5351, 73.1369),
    "Saddar": (33.5984, 73.0531),
    "Commercial Market": (33.6362, 73.0715),
    "Scheme III": (33.5785, 73.0954),
    "F-6": (33.7294, 73.0756),
    "F-7": (33.7215, 73.0562),
    "F-8": (33.7089, 73.0398),
    "F-10": (33.6961, 73.0125),
    "F-11": (33.6844, 72.9885),
    "E-11": (33.6995, 72.9718),
    "G-11": (33.6689, 72.9985),
    "H-13": (33.6458, 72.9822),
    "I-8": (33.6685, 73.0748),
    "I-10": (33.6481, 73.0384),
    "Blue Area": (33.7104, 73.0605),
    "Centaurus": (33.7077, 73.0501),
}

def make_bank_deal_id(bank: str, merchant: str, sector: str) -> str:
    raw = f"{bank}-{merchant}-{sector}".lower()
    slug = re.sub(r"[^a-z0-9]+", "-", merchant.lower()).strip("-")[:24]
    digest = hashlib.md5(raw.encode()).hexdigest()[:6]
    return f"bank-{bank.lower()}-{slug}-{digest}"

def detect_sector_and_coords(text: str):
    upper = text.upper()
    for area_key, coords in TWIN_CITY_AREAS.items():
        if area_key.upper() in upper:
            return area_key, coords[0], coords[1]
    if "RAWALPINDI" in upper or "RWP" in upper:
        return "Saddar", 33.5984, 73.0531
    return "ALL", "", ""

def push_bank_deals(source_key: str, deals: list[dict]):
    if not deals:
        print(f"[SKIP] {source_key}: 0 deals parsed (existing sheet rows preserved).")
        return
    payload = {
        "secret": SYNC_SECRET,
        "sourceKey": source_key,
        "deals": deals,
    }
    res = requests.post(APPS_SCRIPT_URL, json=payload, timeout=30)
    print(f"[BANK SYNC] {source_key} ({len(deals)} deals) -> {res.status_code}: {res.text[:140]}")

# ------------------------------------------------------------------------------
# 1. LIVE PORTAL SCRAPER (Meezan / Public HTML Deal Cards)
# ------------------------------------------------------------------------------
def scrape_meezan_twin_cities() -> list[dict]:
    url = "https://meezanbank.com"
    deals = []
    try:
        resp = requests.get(url, headers=HEADERS, timeout=20)
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, "html.parser")
            for card in soup.select("div, li, tr"):
                txt = " ".join(card.get_text(" ", strip=True).split())
                if len(txt) < 25 or len(txt) > 220:
                    continue
                if not any(city in txt.lower() for city in ["islamabad", "rawalpindi", "f-7", "f-10", "bahria", "saddar"]):
                    continue
                pct_match = re.search(r"(\d{1,2})\s*%", txt)
                if not pct_match:
                    continue
                pct = int(pct_match.group(1))
                merchant = re.split(r"\b(?:up to|flat|\d{1,2}%)\b", txt, flags=re.I)[0].strip(" -:|•")
                if len(merchant) < 3 or len(merchant) > 55:
                    continue
                sector, lat, lng = detect_sector_and_coords(txt)
                deals.append({
                    "id": make_bank_deal_id("Meezan", merchant, sector),
                    "merchant": f"{merchant} — Meezan Card Offer",
                    "category": "Cafe" if any(k in txt.lower() for k in ["cake", "coffee", "bakery", "tea"]) else "Eatery",
                    "sector": sector,
                    "area": txt[:95],
                    "badge": f"{pct}% OFF",
                    "isBogo": False,
                    "discountValue": pct,
                    "maxCap": "Meezan Debit/Credit",
                    "validDays": ["ALL"],
                    "terms": f"Cash: Full Menu Price | Card: {pct}% off via Meezan Bank cards. ({txt[:110]})",
                    "banks": ["Meezan"],
                    "mapsQuery": f"{merchant} {sector} Islamabad Rawalpindi",
                    "sourceUrl": url,
                    "lat": lat,
                    "lng": lng,
                })
    except Exception as exc:
        print(f"[WARN] Meezan live scrape skipped: {exc}")

    # Deduplicate by ID
    unique = {d["id"]: d for d in deals}
    return list(unique.values())

# ------------------------------------------------------------------------------
# 2. EXPANDED TWIN CITIES BANK DIRECTORY (HBL, Alfalah, UBL, Meezan, MCB)
# ------------------------------------------------------------------------------
def get_verified_bank_directory() -> list[dict]:
    """
    Structured Twin Cities bank dining alliances across Rawalpindi & Islamabad.
    Add new rows here or paste from bank PDFs/portals anytime.
    """
    entries = [
        # (Merchant, Category, Area Text, Discount %, Max Cap, Valid Days, Banks, Official Bank URL)
        ("English Tea House", "Cafe", "F-7/2 Street 16, Islamabad", 25, "Max Rs. 2,000", ["Mon", "Tue", "Wed", "Thu"], ["HBL", "UBL"], "https://hbl.com"),
        ("Mocca Coffee", "Cafe", "Kohsar Market F-6/3, Islamabad", 20, "Max Rs. 1,500", ["ALL"], ["HBL", "Meezan"], "https://hbl.com"),
        ("Ox & Grill Steakhouse", "Eatery", "F-7 Markaz (Jinnah Super), Islamabad", 30, "Max Rs. 3,000", ["Mon", "Tue", "Wed"], ["HBL", "Alfalah"], "https://hbl.com"),
        ("Khiva Revolving Restaurant", "Buffet", "Blue Area, Jinnah Avenue, Islamabad", 25, "⏰ 7:30 PM – 11:00 PM", ["ALL"], ["HBL", "Meezan"], "https://hbl.com"),
        ("Mei Kong Chinese", "Eatery", "F-7 Markaz & Bahria Phase 7 Rawalpindi", 25, "Max Rs. 2,500", ["Mon", "Tue", "Wed", "Thu"], ["Meezan", "Alfalah"], "https://meezanbank.com"),
        ("Roasters Coffee House & Grill", "Eatery", "F-7/2 & Bahria Town Phase 7 Rawalpindi", 30, "Max Rs. 2,500", ["Mon", "Tue", "Wed"], ["HBL", "UBL"], "https://hbl.com"),
        ("14th Street Pizza", "Eatery", "F-7, F-10, Bahria Phase 7 & Commercial Market RWP", 30, "Max Rs. 2,000", ["ALL"], ["HBL", "Meezan", "Alfalah"], "https://hbl.com"),
        ("Gloria Jean's Coffees", "Cafe", "F-6, F-7, F-11, Centaurus & Giga Mall DHA RWP", 20, "Max Rs. 1,200", ["ALL"], ["Meezan", "Alfalah"], "https://meezanbank.com"),
        ("Baskin Robbins Ice Cream", "Cafe", "F-7, F-10, Centaurus & Bahria Phase 7 RWP", 20, "Max Rs. 1,000", ["ALL"], ["HBL", "Meezan"], "https://hbl.com"),
        ("Chikachino", "Eatery", "F-7 Markaz & Saddar Rawalpindi", 25, "Max Rs. 1,800", ["Mon", "Tue", "Wed", "Thu"], ["Alfalah", "UBL"], "https://bankalfalah.com"),
        ("Ginyaki Asian Kitchen", "Eatery", "F-7 Markaz & Giga Mall DHA Phase 2 RWP", 25, "Max Rs. 2,200", ["Mon", "Tue", "Wed", "Thu"], ["HBL", "Meezan"], "https://meezanbank.com"),
        ("Taus Traditional Dining", "Eatery", "Beverly Centre F-6, Islamabad", 30, "Max Rs. 2,500", ["Mon", "Tue", "Wed"], ["HBL", "Alfalah"], "https://hbl.com"),
    ]

    deals = []
    for merchant, cat, area, pct, cap, days, banks, url in entries:
        sector, lat, lng = detect_sector_and_coords(area)
        deals.append({
            "id": make_bank_deal_id(banks[0], merchant, sector),
            "merchant": f"{merchant} — Bank Card Deal",
            "category": cat,
            "sector": sector,
            "area": area,
            "badge": f"{pct}% OFF",
            "isBogo": False,
            "discountValue": pct,
            "maxCap": cap,
            "validDays": days,
            "terms": f"Cash: Full Menu Price | Card: Flat {pct}% off ({cap}) on {', '.join(banks)} cards.",
            "banks": banks,
            "mapsQuery": f"{merchant} {area}",
            "sourceUrl": url,
            "lat": lat,
            "lng": lng,
        })
    return deals

if __name__ == "__main__":
    live_meezan = scrape_meezan_twin_cities()
    if live_meezan:
        push_bank_deals("MEEZAN_LIVE_PORTAL", live_meezan)
    push_bank_deals("BANK_DIRECTORY_TC", get_verified_bank_directory())
