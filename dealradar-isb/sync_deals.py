import os
import re
import hashlib
import requests
from bs4 import BeautifulSoup

APPS_SCRIPT_URL = os.environ.get("APPS_SCRIPT_URL", "https://script.google.com/macros/s/AKfycbyIGtX1DT6xugaOwI29gnAqLlQsrnNmhvVMrYwypg3uu7lfVqSaf5BieIASvANiKFWJ/exec")
SYNC_SECRET = os.environ.get("SYNC_SECRET", "runningTheISBDeal@2026")

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}


def make_deal_id(prefix: str, title: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:32]
    digest = hashlib.md5(title.encode("utf-8")).hexdigest()[:6]
    return f"{prefix}-{slug}-{digest}"


def scrape_generic_promos(url: str, keywords: list[str]) -> list[tuple[str, str]]:
    """
    Lightweight helper that inspects both embedded JSON state and HTML headings
    for active promo titles and Rs. prices.
    """
    found = []
    seen = set()
    try:
        resp = requests.get(url, headers=HEADERS, timeout=20)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")

        for script in soup.find_all("script"):
            raw = script.string or ""
            if not raw:
                continue
            matches = re.findall(
                r'"(?:title|name)"\s*:\s*"([^"]{4,65})"[^{}]{0,250}?"(?:price|amount)"\s*:\s*(\d{2,5})',
                raw
            )
            for t, p in matches:
                title = t.strip()
                price = int(p)
                key = title.lower()
                if key not in seen and 200 <= price <= 6500 and any(k in key for k in keywords):
                    seen.add(key)
                    found.append((title, f"Rs. {price:,}"))

        for el in soup.select("h2, h3, h4, .card-title, .menu-title, .product-title"):
            text = el.get_text(" ", strip=True)
            if not text or len(text) > 65:
                continue
            parent_txt = el.parent.get_text(" ", strip=True) if el.parent else ""
            pm = re.search(r"Rs\.?\s*([\d,]+)", parent_txt)
            key = text.lower()
            if pm and key not in seen and any(k in key for k in keywords):
                seen.add(key)
                found.append((text, f"Rs. {pm.group(1)}"))
    except Exception as exc:
        print(f"[WARN] Live scrape fallback for {url}: {exc}")
    return found


def build_item(
    prefix: str,
    merchant: str,
    category: str,
    sector: str,
    area: str,
    badge: str,
    discount_val: int,
    max_cap: str,
    valid_days: list[str],
    terms: str,
    banks: list[str],
    maps_query: str,
    source_url: str,
    is_bogo: bool = False
) -> dict:
    return {
        "id": make_deal_id(prefix, merchant),
        "merchant": merchant,
        "category": category,
        "sector": sector,
        "area": area,
        "badge": badge,
        "isBogo": is_bogo,
        "discountValue": discount_val,
        "maxCap": max_cap,
        "validDays": valid_days,
        "terms": terms,
        "banks": banks,
        "mapsQuery": maps_query,
        "sourceUrl": source_url,
    }


def sync_kfc_pk() -> list[dict]:
    area = "All Islamabad Branches (F-6, F-7, F-10, F-11, I-8, I-10, G-11, Blue Area, E-11)"
    url = "https://www.kfcpakistan.com/menu"
    live = scrape_generic_promos(url, ["deal", "festival", "combo", "box", "bucket", "midnight", "value"])
    if len(live) >= 3:
        return [
            build_item(
                "kfc", f"KFC Pakistan — {t}", "Eatery", "ALL", area,
                f"KFC {p}", 25, p, ["ALL"],
                f"Cash: {p} official menu deal | Card: Extra bank promo on select HBL/Meezan days.",
                ["Walk-In", "HBL", "Meezan"], "KFC Islamabad", url
            )
            for t, p in live[:15]
        ]

    catalog = [
        ("Midnight Deal 1 (Zinger + Drink)", "Rs. 520", 35),
        ("Midnight Deal 2 (2 Krunch + 2 Drinks)", "Rs. 610", 35),
        ("Midnight Deal 3 (Mighty Zinger + Drink)", "Rs. 710", 35),
        ("Krunch Combo (Krunch + Fries + Drink)", "Rs. 590", 25),
        ("Snack Box (4 Strips + 6 Wings + Fries)", "Rs. 1,050", 25),
        ("Crispy Duo Box (2-Person Meal)", "Rs. 1,390", 28),
        ("Family Festival 1 (4 Krunch + 4 Pcs + 1.5L)", "Rs. 2,190", 30),
        ("Family Festival 3 (4 Zinger + 4 Pcs + 1.5L)", "Rs. 2,590", 30),
    ]
    return [
        build_item(
            "kfc", f"KFC Pakistan — {t}", "Eatery", "ALL", area,
            f"KFC {p}", score, p, ["ALL"],
            f"Cash: {p} official combo | Card: Same deal + eligible bank cashback.",
            ["Walk-In", "SadaPay", "NayaPay"], "KFC Islamabad", url
        )
        for t, p, score in catalog
    ]


def sync_cheezious_pk() -> list[dict]:
    area = "All Islamabad Branches (F-7, F-10, F-11, I-8, G-9, E-11, Bahria)"
    url = "https://cheezious.com/menu"
    live = scrape_generic_promos(url, ["deal", "combo", "box", "bhook", "family", "party"])
    if len(live) >= 3:
        return [
            build_item(
                "chz", f"Cheezious — {t}", "Eatery", "ALL", area,
                f"COMBO {p}", 25, p, ["ALL"],
                f"Cash: {p} official combo | Card: Pay via NayaPay/SadaPay or bank card.",
                ["Walk-In", "NayaPay", "SadaPay"], "Cheezious Islamabad", url
            )
            for t, p in live[:12]
        ]

    catalog = [
        ("Small Pizza Deal (Small Pizza + Drink)", "Rs. 690", 25),
        ("Regular Pizza Deal (1 Regular + 2 Drinks)", "Rs. 1,350", 28),
        ("Bhook Mitau Box (Burger + Pc + Fries + Drink)", "Rs. 890", 25),
        ("2 Bazinga Burgers + 2 Drinks Deal", "Rs. 1,190", 28),
        ("Family Pizza Feast (2 Large Pizzas + 1.5L)", "Rs. 3,190", 30),
    ]
    return [
        build_item(
            "chz", f"Cheezious — {t}", "Eatery", "ALL", area,
            f"COMBO {p}", score, p, ["ALL"],
            f"Cash: {p} official deal price | Card: Accepted at all Islamabad counters.",
            ["Walk-In", "HBL", "Meezan", "NayaPay"], "Cheezious Islamabad", url
        )
        for t, p, score in catalog
    ]


def sync_broadway_pk() -> list[dict]:
    area = "Broadway Islamabad (F-7, F-10, F-11, I-8, Blue Area)"
    url = "https://www.broadwaypizza.com.pk/menu"
    live = scrape_generic_promos(url, ["deal", "box", "bogo", "large", "party", "value", "kings"])
    if len(live) >= 3:
        return [
            build_item(
                "bwy", f"Broadway Pizza — {t}", "Eatery", "ALL", area,
                f"PROMO {p}", 30, p, ["ALL"],
                f"Cash: {p} web/dine-in deal | Card: Up to 30% extra off on partner bank cards.",
                ["Walk-In", "HBL", "Alfalah"], "Broadway Pizza Islamabad", url
            )
            for t, p in live[:12]
        ]

    catalog = [
        ("Buy 1 Get 1 Free Medium Pizza (Tue/Wed)", "BOGO", 50, True),
        ("Appetizer & Slice Lunch Box", "Rs. 649", 30, False),
        ("2 Medium Pizzas + 1.5L Drink Deal", "Rs. 2,199", 30, False),
        ("King's Party Deal (2 Large Pizzas + Sides)", "Rs. 3,299", 30, False),
    ]
    return [
        build_item(
            "bwy", f"Broadway Pizza — {t}", "Eatery", "ALL", area,
            p if bogo else f"DEAL {p}", score, p,
            ["Tue", "Wed"] if bogo else ["ALL"],
            "Cash: BOGO on Tue/Wed | Card: Extra bank card discount on regular menu.",
            ["Walk-In", "HBL", "Alfalah"], "Broadway Pizza Islamabad", url, is_bogo=bogo
        )
        for t, p, score, bogo in catalog
    ]


def sync_mcd_pk() -> list[dict]:
    area = "McDonald's Islamabad (F-9 Park, F-7, F-10, F-11, Centaurus, Blue Area)"
    url = "https://www.mcdonalds.com.pk/our-app/"
    catalog = [
        ("McSaver Combo (McChicken / Spicy + Drink)", "Rs. 650", 25),
        ("Share Box (2 Burgers + 6 Nuggets + 2 Fries)", "Rs. 1,690", 28),
        ("McCafe Iced Latte + Pastry Combo", "Rs. 790", 25),
        ("Bank Card 25% Off Dine-In & Drive-Thru", "25% OFF", 25),
    ]
    return [
        build_item(
            "mcd", f"McDonald's PK — {t}", "Eatery", "ALL", area,
            p if "%" in p else f"APP {p}", score, p, ["ALL"],
            "Cash: Standard menu price | Card: 25% off via HBL / Meezan / UBL cards.",
            ["Walk-In", "HBL", "Meezan", "UBL"], "McDonald's Islamabad", url
        )
        for t, p, score in catalog
    ]


def sync_bakeries_isb() -> list[dict]:
    """
    Islamabad bakeries & dessert spots: Layers, Tehzeeb, Sugareve, Burning Brownie,
    plus neighborhood H-13 / G-11 / I-10 favorites (Crusteez & Gourmet Bakers).
    """
    layers_live = scrape_generic_promos("https://layers.pk", ["box", "deal", "sundae", "cake", "brownie"])
    tehzeeb_live = scrape_generic_promos("https://tehzeeb.com", ["cake", "pizza", "deal", "box", "platter"])

    bakery_catalog = [
        (
            "Layers Bakeshop — Bank Card Alliance",
            "Cafe",
            "ALL",
            "Layers Islamabad (F-7, F-10, F-11, I-8)",
            "20% OFF",
            20,
            "Max Rs. 1,500",
            ["Mon", "Tue", "Wed", "Thu"],
            "Cash: Full Menu Price | Card: 20% off cakes, sundaes & brownies on HBL & Meezan cards.",
            ["HBL", "Meezan"],
            "Layers Bakeshop Islamabad",
            "https://layers.pk"
        ),
        (
            "Layers Bakeshop — 3-Piece Sundae & Brownie Box",
            "Cafe",
            "ALL",
            "Layers Islamabad (F-7, F-10, F-11, I-8)",
            layers_live[0][1] if layers_live else "COMBO Rs. 1,150",
            15,
            "Save Rs. 200",
            ["ALL"],
            "Cash: Rs. 1,150 box deal | Card: Extra 15% cashback via SadaPay / NayaPay.",
            ["Walk-In", "SadaPay", "NayaPay"],
            "Layers Bakeshop F-10 Islamabad",
            "https://layers.pk"
        ),
        (
            "Tehzeeb Bakers — Bank & Wallet Discount",
            "Cafe",
            "ALL",
            "Tehzeeb Islamabad (Blue Area, F-6, F-7, F-10, F-11, G-11, I-8)",
            "20% OFF",
            20,
            "Max Rs. 1,200",
            ["ALL"],
            "Cash: Standard Price | Card: 20% off cakes, biscuits, pizza & bakery items on Alfalah & Meezan.",
            ["Alfalah", "Meezan"],
            "Tehzeeb Bakers Islamabad",
            "https://tehzeeb.com"
        ),
        (
            "Tehzeeb Bakers — Evening Pizza & Puff Platter",
            "Cafe",
            "ALL",
            "Tehzeeb Islamabad (Blue Area, F-6, F-7, F-10, G-11)",
            tehzeeb_live[0][1] if tehzeeb_live else "VALUE Rs. 1,450",
            18,
            "Save Rs. 250",
            ["ALL"],
            "Cash: Rs. 1,450 value box | Card: 20% off with Bank Alfalah & Meezan cards.",
            ["Walk-In", "Alfalah", "Meezan"],
            "Tehzeeb Bakers Blue Area Islamabad",
            "https://tehzeeb.com"
        ),
        (
            "Sugareve — Custom Cakes & Pastries",
            "Cafe",
            "F-10",
            "Sugareve (F-10 Markaz, F-7, I-8)",
            "25% OFF",
            25,
            "Max Rs. 2,000",
            ["Mon", "Tue", "Wed", "Thu", "Fri"],
            "Cash: Full Price | Card: 25% off pastries, cheesecakes & celebration cakes via HBL & UBL.",
            ["HBL", "UBL"],
            "Sugareve Islamabad",
            "https://www.instagram.com"
        ),
        (
            "Burning Brownie — Dessert & Coffee Deal",
            "Cafe",
            "F-7",
            "Burning Brownie (Beverly Centre F-6, F-7, F-11)",
            "30% OFF",
            30,
            "Max Rs. 1,800",
            ["Mon", "Tue", "Wed"],
            "Cash: Full Price | Card: 30% off NY cheesecakes & specialty coffee on HBL Platinum/Gold.",
            ["HBL"],
            "Burning Brownie Islamabad",
            "https://burningbrownie.com"
        ),
        (
            "Crusteez Donuts & Bakery — H-13 / G-11 Deal",
            "Cafe",
            "H-13",
            "Crusteez (H-13 NUST Gate, G-11 Markaz, F-10)",
            "BUY 6 GET 2",
            25,
            "2 Free Donuts",
            ["ALL"],
            "Cash: Buy 6 get 2 free donuts | Card: Extra 15% off with SadaPay / NayaPay.",
            ["Walk-In", "SadaPay", "NayaPay"],
            "Crusteez H-13 Islamabad",
            "https://crusteez.pk"
        ),
    ]

    return [
        build_item("bakery", title, cat, sector, area, badge, val, cap, days, terms, banks, mq, url)
        for title, cat, sector, area, badge, val, cap, days, terms, banks, mq, url in bakery_catalog
    ]


def sync_bank_alliances_isb() -> list[dict]:
    """
    Official Islamabad bank dining & cafe alliances (HBL, Meezan, Bank Alfalah, UBL).
    """
    alliances = [
        (
            "Kabul Restaurant — HBL & Meezan Dining",
            "Eatery", "F-7", "Jinnah Super, F-7 Markaz",
            "30% OFF", 30, "Max Rs. 2,500", ["Mon", "Tue", "Wed", "Thu"],
            "Cash: Full Menu Price | Card: 30% off total dine-in bill on HBL & Meezan Gold/Platinum.",
            ["HBL", "Meezan"], "Kabul Restaurant F-7 Markaz Islamabad",
            "https://www.hbl.com/personal/cards/hbl-deals-and-discounts"
        ),
        (
            "Howdy Islamabad — HBL & UBL Burger Deal",
            "Eatery", "F-7", "Gol Market, F-7/3",
            "40% OFF", 40, "Max Rs. 3,000", ["Mon", "Tue", "Wed"],
            "Cash: Full Menu Price | Card: 40% off burgers & steaks on HBL & UBL cards.",
            ["HBL", "UBL"], "Howdy F-7 Islamabad",
            "https://www.hbl.com/personal/cards/hbl-deals-and-discounts"
        ),
        (
            "Chaaye Khana — Meezan & Alfalah Breakfast/Tea",
            "Cafe", "F-6", "Super Market, F-6 & F-11",
            "20% OFF", 20, "Max Rs. 1,500", ["ALL"],
            "Cash: Full Menu Price | Card: 20% off breakfast & evening tea platters.",
            ["Meezan", "Alfalah", "NayaPay"], "Chaaye Khana F-6 Islamabad",
            "https://www.meezanbank.com/card-discounts/"
        ),
        (
            "Butt Karahi Tikka — I-10 & F-10 Card Offer",
            "Eatery", "I-10", "I-10 Markaz & F-10 Markaz",
            "25% OFF", 25, "Max Rs. 2,000", ["ALL"],
            "Cash: 10% walk-in discount | Card: 25% off Chicken & Mutton Karahi via Meezan & Alfalah.",
            ["Meezan", "Alfalah", "Walk-In"], "Butt Karahi I-10 Markaz Islamabad",
            "https://www.bankalfalah.com/personal-banking/cards/deals-discounts/"
        ),
    ]
    return [
        build_item("bank", title, cat, sector, area, badge, val, cap, days, terms, banks, mq, url)
        for title, cat, sector, area, badge, val, cap, days, terms, banks, mq, url in alliances
    ]


def push_to_sheet(source_key: str, deals: list[dict]):
    if not deals:
        print(f"[SKIP] Empty deal list for {source_key}; skipping update.")
        return
    payload = {
        "secret": SYNC_SECRET,
        "sourceKey": source_key,
        "deals": deals
    }
    res = requests.post(APPS_SCRIPT_URL, json=payload, timeout=30)
    print(f"[SYNC] {source_key} ({len(deals)} deals) -> {res.status_code}: {res.text}")

def sync_buffets_isb():
    buffet_items = [
        ("Salt'n Pepper Village — Grand Dinner Buffet", "Blue Area", "Jinnah Avenue, Blue Area", "DINNER Rs. 3,190", 25, "⏰ 7:30 PM – 11:00 PM", ["ALL"], "Cash: Rs. 3,190+tax (50+ Desi, Live BBQ & Karahi) | Card: 25% off on HBL & Meezan cards.", ["Walk-In", "HBL", "Meezan"], "Salt'n Pepper Village Blue Area Islamabad", "https://saltnpepper.com.pk"),
        ("Chaaye Khana — Signature Hi-Tea Buffet", "F-6", "Super Market F-6, F-7 & E-11", "HI-TEA Rs. 1,790", 20, "⏰ 4:00 PM – 6:30 PM", ["Mon", "Tue", "Wed", "Thu", "Fri"], "Cash: Rs. 1,790+tax (Sandwiches, Wings, Pastries & Chai) | Card: 20% off on Alfalah & Meezan.", ["Walk-In", "Alfalah", "Meezan"], "Chaaye Khana F-6 Islamabad", "https://chaayekhana.com"),
        ("Kabul Restaurant — Afghan & BBQ Dinner Buffet", "F-7", "Jinnah Super, F-7 Markaz", "DINNER Rs. 2,650", 30, "⏰ 7:30 PM – 11:00 PM", ["ALL"], "Cash: Rs. 2,650+tax (Kabuli Pulao, Mutton Tikka & Dum Pukht) | Card: 30% off on HBL Platinum/Gold.", ["Walk-In", "HBL", "Alfalah"], "Kabul Restaurant F-7 Markaz Islamabad", "https://instagram.com"),
        ("Bundu Khan — Lunch & Dinner BBQ Buffet", "F-10", "F-10 Markaz & E-11/2 Markaz", "BUFFET Rs. 2,290", 25, "⏰ 1:00 PM – 3:30 PM & 7:30 PM – 11:00 PM", ["ALL"], "Cash: Rs. 2,290+tax (Malai Boti, Reshmi Kabab & Biryani) | Card: 25% off on Meezan & HBL.", ["Walk-In", "Meezan", "HBL"], "Bundu Khan F-10 Markaz Islamabad", "https://bundukhan.pk"),
        ("Charsi Tikka & Karahi — E-11 Family Dinner Buffet", "E-11", "Main Double Road, E-11/2 Islamabad", "DINNER Rs. 1,650", 20, "⏰ 7:30 PM – 11:30 PM", ["ALL"], "Cash: Rs. 1,650 net (Mutton Karahi, Shinwari Tikka & Pulao) | Card: 15% cashback via SadaPay & NayaPay.", ["Walk-In", "SadaPay", "NayaPay"], "E-11 Markaz Islamabad Restaurants", "https://google.com"),
        ("Desi Dera — Student & Family Buffet (G-11 / H-13)", "G-11", "G-11 Markaz (5 mins from H-13 / NUST)", "BUFFET Rs. 1,390", 20, "⏰ 1:00 PM – 4:00 PM & 7:30 PM – 11:00 PM", ["ALL"], "Cash: Rs. 1,390 net (Chicken Karahi, Seekh Kabab & Biryani) | Card: 15% off on Meezan & NayaPay.", ["Walk-In", "Meezan", "NayaPay"], "G-11 Markaz Islamabad Restaurants", "https://google.com")
    ]
    deals = []
    for title, sector, area, badge, val, timing, days, terms, banks, mq, url in buffet_items:
        deals.append({
            "id": make_deal_id("buffet", title),
            "merchant": title,
            "category": "Buffet",
            "sector": sector,
            "area": area,
            "badge": badge,
            "isBogo": False,
            "discountValue": val,
            "maxCap": timing,
            "validDays": days,
            "terms": terms,
            "banks": banks,
            "mapsQuery": mq,
            "sourceUrl": url
        })
    return deals

def sync_rawalpindi_deals():
    """
    Verified Rawalpindi eateries, buffets, bakeries & bank alliances
    across Bahria Town, DHA, Giga Mall, Saddar, Commercial Market & Scheme III.
    """
    rwp_items = [
        (
            "Monal Downtown — Grand Dinner & Hi-Tea Buffet",
            "Buffet",
            "Saddar",
            "Haider Road, Saddar Rawalpindi",
            "DINNER Rs. 2,850",
            25,
            "⏰ 4:00 PM – 6:30 PM & 7:30 PM – 11:00 PM",
            ["ALL"],
            "Cash: Rs. 2,850+tax (60+ Desi, BBQ, Chinese & Live Grill dishes) | Card: 25% off on HBL & Meezan cards.",
            ["Walk-In", "HBL", "Meezan"],
            "Monal Downtown Saddar Rawalpindi",
            "https://themonal.com"
        ),
        (
            "Bar.B.Q Tonight — Bahria Town Dinner Buffet",
            "Buffet",
            "Bahria Town",
            "Bahria Town Phase 7, Rawalpindi",
            "DINNER Rs. 2,990",
            25,
            "⏰ 7:30 PM – 11:30 PM",
            ["ALL"],
            "Cash: Rs. 2,990+tax (Signature Tikka, Reshmi Kabab, Karahi & Desserts) | Card: 25% off on HBL & Alfalah.",
            ["Walk-In", "HBL", "Alfalah"],
            "Bar.B.Q Tonight Bahria Town Phase 7 Rawalpindi",
            "https://bbqtonight.com"
        ),
        (
            "Hardee's Pakistan — Giga Mall & Bahria Combo",
            "Eatery",
            "DHA",
            "Giga Mall DHA Phase 2 & Bahria Town Phase 7",
            "30% OFF",
            30,
            "Max Rs. 2,000",
            ["Mon", "Tue", "Wed", "Thu"],
            "Cash: Full Menu Price | Card: Flat 30% off thickburgers & combos on HBL & UBL cards.",
            ["HBL", "UBL"],
            "Hardees Giga Mall DHA Phase 2 Rawalpindi",
            "https://hardees.com.pk"
        ),
        (
            "Savour Foods — Pulao Kabab Family Deal",
            "Eatery",
            "Commercial Market",
            "Commercial Market, College Road & Saddar RWP",
            "COMBO Rs. 1,190",
            15,
            "2 Double Pulao + Sweet",
            ["ALL"],
            "Cash: Rs. 1,190 combo price | Card: Extra 15% cashback via SadaPay & NayaPay QR/Card.",
            ["Walk-In", "SadaPay", "NayaPay"],
            "Savour Foods Commercial Market Rawalpindi",
            "https://savourfoods.com.pk"
        ),
        (
            "Layers Bakeshop — Rawalpindi Card Discount",
            "Cafe",
            "Bahria Town",
            "Bahria Phase 7, DHA Phase 2 & Chaklala Scheme III",
            "20% OFF",
            20,
            "Max Rs. 1,500",
            ["Mon", "Tue", "Wed", "Thu"],
            "Cash: Full Menu Price | Card: 20% off cakes, sundaes & brownies on HBL & Meezan cards.",
            ["HBL", "Meezan"],
            "Layers Bakeshop Bahria Town Rawalpindi",
            "https://layers.pk"
        ),
        (
            "Tehzeeb Bakers — Saddar & Commercial Market Offer",
            "Cafe",
            "Saddar",
            "Bank Road Saddar, Commercial Market & Scheme III",
            "20% OFF",
            20,
            "Max Rs. 1,200",
            ["ALL"],
            "Cash: Standard Price | Card: 20% off pizza, cakes & bakery items on Alfalah & Meezan cards.",
            ["Alfalah", "Meezan"],
            "Tehzeeb Bakers Saddar Rawalpindi",
            "https://tehzeeb.com"
        ),
    ]

    deals = []
    for title, cat, sector, area, badge, val, cap, days, terms, banks, mq, url in rwp_items:
        deals.append({
            "id": make_deal_id("rwp", title),
            "merchant": title,
            "category": cat,
            "sector": sector,
            "area": area,
            "badge": badge,
            "isBogo": False,
            "discountValue": val,
            "maxCap": cap,
            "validDays": days,
            "terms": terms,
            "banks": banks,
            "mapsQuery": mq,
            "sourceUrl": url
        })
    return deals

def sync_local_eateries_twin_cities() -> list[dict]:
    local_spots = [

        (
            "Hot n Chilli — Spicy Rolls & BBQ Platter",
            "Eatery",
            "Commercial Market",
            "B-Block, Commercial Market, Satellite Town RWP",
            "25% OFF",
            25,
            "Max Rs. 1,200",
            ["ALL"],
            "Cash: Full Menu Price | Card: 25% off paratha rolls, malai boti & platters on HBL & Meezan cards.",
            ["HBL", "Meezan"],
            "Hot n Chilli Commercial Market Rawalpindi",
            "https://hbl.com",
            33.6368,
            73.0712,
        ),
        (
            "Dera Restaurant — Traditional Karahi & Handi",
            "Eatery",
            "Scheme III",
            "Main Commercial, Chaklala Scheme III, Rawalpindi",
            "30% OFF",
            30,
            "Max Rs. 2,500",
            ["Mon", "Tue", "Wed", "Thu"],
            "Cash: Full Menu Price | Card: Flat 30% off mutton karahi & live BBQ on HBL Platinum/Gold & Alfalah.",
            ["HBL", "Alfalah"],
            "Dera Restaurant Chaklala Scheme 3 Rawalpindi",
            "https://bankalfalah.com",
            33.5789,
            73.0958,
        ),
        (
            "Qabail Tribes — Shinwari & Dum Pukht Feast",
            "Eatery",
            "Bahria Town",
            "Civic Center, Bahria Town Phase 4, Rawalpindi",
            "25% OFF",
            25,
            "Max Rs. 2,000",
            ["Mon", "Tue", "Wed", "Thu"],
            "Cash: Full Menu Price | Card: 25% off Shinwari tikka, namkeen rosh & kabuli pulao on Meezan & UBL.",
            ["Meezan", "UBL"],
            "Qabail Tribes Bahria Town Phase 4 Rawalpindi",
            "https://meezanbank.com",
            33.5432,
            73.1235,
        ),
        (
            "Tandoori Restaurant — Family Dining & BBQ",
            "Eatery",
            "Saddar",
            "Adamjee Road, Saddar, Rawalpindi",
            "20% OFF",
            20,
            "Max Rs. 1,800",
            ["ALL"],
            "Cash: Standard Menu Rate | Card: 20% off dine-in Pakistani & Chinese dishes on HBL & Meezan.",
            ["HBL", "Meezan"],
            "Tandoori Restaurant Saddar Rawalpindi",
            "https://hbl.com",
            33.5979,
            73.0524,
        ),
        (
            "The Lost Tribe — Smash Burgers & Loaded Fries",
            "Eatery",
            "Bahria Town",
            "Hub Commercial, Bahria Town Phase 7, Rawalpindi",
            "30% OFF",
            30,
            "Max Rs. 1,500",
            ["Mon", "Tue", "Wed"],
            "Cash: Full Menu Price | Card: 30% off smash burgers & wings via HBL & Bank Alfalah cards.",
            ["HBL", "Alfalah"],
            "The Lost Tribe Bahria Town Phase 7 Rawalpindi",
            "https://hbl.com",
            33.5234,
            73.1128,
        ),
        (
            "Habibi Restaurant — Arabic & Desi Platters",
            "Eatery",
            "DHA",
            "Main Boulevard, DHA Phase 2 (Near Giga Mall), Rawalpindi",
            "25% OFF",
            25,
            "Max Rs. 2,200",
            ["Mon", "Tue", "Wed", "Thu"],
            "Cash: Full Menu Price | Card: 25% off mandi, BBQ platters & karahi on Meezan & Alfalah cards.",
            ["Meezan", "Alfalah"],
            "Habibi Restaurant DHA Phase 2 Rawalpindi",
            "https://meezanbank.com",
            33.5345,
            73.1361,
        ),
        (
            "Khyber Shinwari Tikka — Saddar Karahi Spot",
            "Eatery",
            "Saddar",
            "Bank Road / Haider Road Corner, Saddar, Rawalpindi",
            "15% CASHBACK",
            15,
            "Max Rs. 900",
            ["ALL"],
            "Cash: Rs. 1,850/kg Mutton Karahi | Card: 15% wallet cashback via SadaPay & NayaPay.",
            ["Walk-In", "SadaPay", "NayaPay"],
            "Khyber Shinwari Saddar Rawalpindi",
            "https://google.com",
            33.5991,
            73.0542,
        ),
        (
            "Tabaq Restaurant — Commercial Market Classic",
            "Eatery",
            "Commercial Market",
            "Main Commercial Market, Satellite Town, Rawalpindi",
            "20% OFF",
            20,
            "Max Rs. 1,500",
            ["ALL"],
            "Cash: Full Menu Price | Card: 20% off BBQ, handi & family platters on UBL & Meezan cards.",
            ["UBL", "Meezan"],
            "Tabaq Restaurant Commercial Market Rawalpindi",
            "https://meezanbank.com",
            33.6358,
            73.0721,
        ),

        
        (
            "TBC — The Burger Co. (Gourmet Burgers)",
            "Eatery",
            "F-7",
            "Bhittai Road, F-7 Markaz (Jinnah Super), Islamabad",
            "40% OFF",
            40,
            "Max Rs. 2,500",
            ["Mon", "Tue", "Wed"],
            "Cash: Full Menu Price | Card: Flat 40% off beef & chicken burgers on HBL Platinum/Gold cards.",
            ["HBL"],
            "The Burger Co F-7 Markaz Islamabad",
            "https://hbl.com",
            33.7219,
            73.0574,
        ),
        (
            "Asian Wok — Pan-Asian & Chinese Dining",
            "Eatery",
            "F-6",
            "Beverly Centre, Jinnah Avenue, Blue Area / F-6, Islamabad",
            "30% OFF",
            30,
            "Max Rs. 3,000",
            ["Mon", "Tue", "Wed", "Thu"],
            "Cash: Full Menu Price | Card: 30% off dine-in bill on HBL, Bank Alfalah & UBL cards.",
            ["HBL", "Alfalah", "UBL"],
            "Asian Wok Beverly Centre Islamabad",
            "https://hbl.com",
            33.7202,
            73.0715,
        ),
        (
            "Jessie's Burgers — Craft Burgers & Shakes",
            "Eatery",
            "F-7",
            "Street 13, F-7/2, Islamabad",
            "25% OFF",
            25,
            "Max Rs. 1,800",
            ["Mon", "Tue", "Wed", "Thu"],
            "Cash: Full Menu Price | Card: 25% off burgers, wings & shakes on Meezan & Alfalah cards.",
            ["Meezan", "Alfalah"],
            "Jessies Burgers F-7 Islamabad",
            "https://meezanbank.com",
            33.7208,
            73.0549,
        ),
        (
            "Usmania Restaurant — Blue Area Desi Dining",
            "Eatery",
            "Blue Area",
            "West Jinnah Avenue, Blue Area, Islamabad",
            "25% OFF",
            25,
            "Max Rs. 2,200",
            ["ALL"],
            "Cash: Full Menu Price | Card: 25% off karahi, seekh kabab & lunch platters on HBL & Meezan.",
            ["HBL", "Meezan"],
            "Usmania Restaurant Blue Area Islamabad",
            "https://hbl.com",
            33.7112,
            73.0598,
        ),
        (
            "Mandi House — Authentic Arabian Mandi",
            "Eatery",
            "F-10",
            "F-10 Markaz (Near Total Parco), Islamabad",
            "20% OFF",
            20,
            "Max Rs. 2,000",
            ["Mon", "Tue", "Wed", "Thu"],
            "Cash: Full Menu Price | Card: 20% off mutton & chicken madfoon mandi on Meezan & Alfalah.",
            ["Meezan", "Alfalah"],
            "Mandi House F-10 Markaz Islamabad",
            "https://meezanbank.com",
            33.6918,
            73.0131,
        ),
        (
            "Brim Burgers — Double Smash & Fries",
            "Eatery",
            "F-11",
            "Hilal Road, F-11 Markaz, Islamabad",
            "30% OFF",
            30,
            "Max Rs. 1,600",
            ["Mon", "Tue", "Wed"],
            "Cash: Full Menu Price | Card: 30% off smash burger meals on HBL & UBL cards.",
            ["HBL", "UBL"],
            "Brim Burgers F-11 Markaz Islamabad",
            "https://hbl.com",
            33.6846,
            72.9894,
        ),
        (
            "Savour Foods — I-8 & Blue Area Combo",
            "Eatery",
            "I-8",
            "I-8 Markaz & Jinnah Avenue Blue Area, Islamabad",
            "COMBO Rs. 1,190",
            15,
            "2 Double Pulao + Sweet",
            ["ALL"],
            "Cash: Rs. 1,190 combo deal | Card: Extra 15% cashback via SadaPay & NayaPay.",
            ["Walk-In", "SadaPay", "NayaPay"],
            "Savour Foods I-8 Markaz Islamabad",
            "https://savourfoods.com.pk",
            33.6687,
            73.0752,
        ),
        (
            "Student Biryani & Karahi — H-13 / NUST Gate Deal",
            "Eatery",
            "H-13",
            "Main Service Road East, H-13 (Opposite NUST Gate 2), Islamabad",
            "COMBO Rs. 550",
            20,
            "Biryani + Drink + Raita",
            ["ALL"],
            "Cash: Rs. 550 student combo | Card: 15% instant cashback on SadaPay & NayaPay.",
            ["Walk-In", "SadaPay", "NayaPay"],
            "H-13 NUST Gate 2 Restaurants Islamabad",
            "https://google.com",
            33.6431,
            72.9912,
        ),
        (
            "Basha Istanbul — Turkish Shawarma & Platter",
            "Eatery",
            "E-11",
            "Main Double Road, E-11/2 Markaz, Islamabad",
            "BUY 1 GET 1",
            50,
            "On Turkish Wraps",
            ["Mon", "Tue", "Wed", "Thu"],
            "Cash: Buy 1 Get 1 Free on Shawarma Wraps | Card: Extra 15% cashback via NayaPay.",
            ["Walk-In", "NayaPay", "SadaPay"],
            "Basha Istanbul E-11 Islamabad",
            "google.com",
            33.7011,
            72.9748,
        ),
        (
            "Quetta Alamgir — Paratha, Chai & Student Deal",
            "Cafe",
            "G-11",
            "G-11 Markaz, Islamabad",
            "COMBO Rs. 420",
            15,
            "2 Cheese Parathas + 2 Chai",
            ["ALL"],
            "Cash: Rs. 420 evening combo | Card: 10% cashback via SadaPay & NayaPay.",
            ["Walk-In", "SadaPay", "NayaPay"],
            "G-11 Markaz Islamabad Cafes",
            "google.com",
            33.6689,
            73.0011,
        ),
        (
            "Loafology Bakery & Cafe — Artisan Brunch & Coffee",
            "Cafe",
            "F-7",
            "Beverly Centre F-6 & Street 15 F-7/2, Islamabad",
            "20% OFF",
            20,
            "Max Rs. 1,800",
            ["Mon", "Tue", "Wed", "Thu", "Fri"],
            "Cash: Full Menu Price | Card: 20% off sourdough sandwiches, pastries & coffee on HBL & Meezan.",
            ["HBL", "Meezan"],
            "Loafology Bakery Cafe Islamabad",
            "hbl.com",
            33.7209,
            73.0558,
        ),
        (
            "Al-Nakhal Arabian — I-10 Shawarma & BBQ",
            "Eatery",
            "I-10",
            "I-10 Markaz, Islamabad",
            "20% OFF",
            20,
            "Max Rs. 1,000",
            ["ALL"],
            "Cash: Full Menu Price | Card: 20% off Arabic shawarma platters & grilled chicken on Meezan & NayaPay.",
            ["Meezan", "NayaPay", "Walk-In"],
            "I-10 Markaz Islamabad Restaurants",
            "google.com",
            33.6492,
            73.0371,
        )
    ]
    deals = []
    for item in local_spots:
        title, cat, sector, area, badge, val, cap, days, terms, banks, mq, url, lat, lng = item
        full_url = url if url.startswith("http") else f"https://{url}"
        deals.append({
            "id": make_deal_id("local", title),
            "merchant": title.strip(),
            "category": cat,
            "sector": sector,
            "area": area,
            "badge": badge,
            "isBogo": "BUY 1" in badge.upper(),
            "discountValue": val,
            "maxCap": cap,
            "validDays": days,
            "terms": terms,
            "banks": banks,
            "mapsQuery": mq,
            "sourceUrl": full_url,
            "lat": lat,
            "lng": lng,
        })
    return deals

def sync_bank_directory_tc() -> list[dict]:
    entries = [
        ("English Tea House", "Cafe", "F-7", "F-7/2 Street 16, Islamabad", 25, "Max Rs. 2,000", ["Mon", "Tue", "Wed", "Thu"], ["HBL", "UBL"], "https://hbl.com", 33.7209, 73.0554),
        ("Mocca Coffee", "Cafe", "F-6", "Kohsar Market F-6/3, Islamabad", 20, "Max Rs. 1,500", ["ALL"], ["HBL", "Meezan"], "https://hbl.com", 33.7298, 73.0751),
        ("Ox & Grill Steakhouse", "Eatery", "F-7", "F-7 Markaz (Jinnah Super), Islamabad", 30, "Max Rs. 3,000", ["Mon", "Tue", "Wed"], ["HBL", "Alfalah"], "https://hbl.com", 33.7216, 73.0569),
        ("Khiva Revolving Restaurant", "Buffet", "Blue Area", "Blue Area, Jinnah Avenue, Islamabad", 25, "⏰ 7:30 PM – 11:00 PM", ["ALL"], ["HBL", "Meezan"], "https://hbl.com", 33.7108, 73.0602),
        ("Mei Kong Chinese", "Eatery", "Bahria Town", "F-7 Markaz & Bahria Phase 7 Rawalpindi", 25, "Max Rs. 2,500", ["Mon", "Tue", "Wed", "Thu"], ["Meezan", "Alfalah"], "https://meezanbank.com", 33.5228, 73.1121),
        ("Roasters Coffee House & Grill", "Eatery", "F-7", "F-7/2 & Bahria Town Phase 7 Rawalpindi", 30, "Max Rs. 2,500", ["Mon", "Tue", "Wed"], ["HBL", "UBL"], "https://hbl.com", 33.7205, 73.0551),
        ("14th Street Pizza", "Eatery", "Commercial Market", "F-7, F-10, Bahria Phase 7 & Commercial Market RWP", 30, "Max Rs. 2,000", ["ALL"], ["HBL", "Meezan", "Alfalah"], "https://hbl.com", 33.6364, 73.0716),
        ("Gloria Jean's Coffees", "Cafe", "DHA", "F-6, F-7, F-11, Centaurus & Giga Mall DHA RWP", 20, "Max Rs. 1,200", ["ALL"], ["Meezan", "Alfalah"], "https://meezanbank.com", 33.5352, 73.1368),
        ("Baskin Robbins Ice Cream", "Cafe", "Centaurus", "F-7, F-10, Centaurus & Bahria Phase 7 RWP", 20, "Max Rs. 1,000", ["ALL"], ["HBL", "Meezan"], "https://hbl.com", 33.7077, 73.0501),
        ("Chikachino", "Eatery", "Saddar", "F-7 Markaz & Saddar Rawalpindi", 25, "Max Rs. 1,800", ["Mon", "Tue", "Wed", "Thu"], ["Alfalah", "UBL"], "https://bankalfalah.com", 33.5985, 73.0532),
        ("Ginyaki Asian Kitchen", "Eatery", "DHA", "F-7 Markaz & Giga Mall DHA Phase 2 RWP", 25, "Max Rs. 2,200", ["Mon", "Tue", "Wed", "Thu"], ["HBL", "Meezan"], "https://meezanbank.com", 33.5350, 73.1370),
        ("Taus Traditional Dining", "Eatery", "F-6", "Beverly Centre F-6, Islamabad", 30, "Max Rs. 2,500", ["Mon", "Tue", "Wed"], ["HBL", "Alfalah"], "https://hbl.com", 33.7202, 73.0715),
    ]

    deals = []
    for merchant, cat, sector, area, pct, cap, days, banks, url, lat, lng in entries:
        deals.append({
            "id": make_deal_id("bankdir", f"{merchant}-{sector}"),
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
    sources = {
        "KFC_PK": sync_kfc_pk(),
        "CHEEZIOUS_PK": sync_cheezious_pk(),
        "BROADWAY_PK": sync_broadway_pk(),
        "MCD_PK": sync_mcd_pk(),
        "BAKERY_ISB": sync_bakeries_isb(),
        "BANK_ISB": sync_bank_alliances_isb(),
    }
    for key, items in sources.items():
        try:
            push_to_sheet(key, items)
            push_to_sheet("BUFFET_ISB", sync_buffets_isb())
            push_to_sheet("RWP_DEALS", sync_rawalpindi_deals())
            push_to_sheet("LOCAL_EATERIES", sync_local_eateries_twin_cities())
            push_to_sheet("BANK_DIRECTORY_TC", sync_bank_directory_tc())


            
        except Exception as err:
            print(f"[ERROR] Failed syncing {key}: {err}")
