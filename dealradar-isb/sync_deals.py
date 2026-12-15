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
        "Chrome/127.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}


def make_deal_id(prefix: str, title: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:32]
    digest = hashlib.md5(title.encode("utf-8")).hexdigest()[:6]
    return f"{prefix}-{slug}-{digest}"


def build_deal(
    prefix: str,
    brand: str,
    title: str,
    category: str,
    sector: str,
    area: str,
    badge: str,
    discount_value: int,
    max_cap: str,
    valid_days: list[str],
    terms: str,
    banks: list[str],
    maps_query: str,
    source_url: str,
    is_bogo: bool = False,
) -> dict:
    return {
        "id": make_deal_id(prefix, f"{brand}-{title}"),
        "merchant": f"{brand} — {title}",
        "category": category,
        "sector": sector,
        "area": area,
        "badge": badge,
        "isBogo": is_bogo,
        "discountValue": discount_value,
        "maxCap": max_cap,
        "validDays": valid_days,
        "terms": terms,
        "banks": banks,
        "mapsQuery": maps_query,
        "sourceUrl": source_url,
    }


def parse_live_html_deals(urls: list[str], prefix: str, brand: str, area: str, maps_query: str, keywords: list[str]) -> list[dict]:
    discovered = []
    seen = set()

    for page_url in urls:
        try:
            resp = requests.get(page_url, headers=HEADERS, timeout=20)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "html.parser")

            # Strategy A: Embedded JSON payloads
            for script in soup.find_all("script"):
                raw_js = script.string or ""
                if not raw_js:
                    continue
                matches = re.findall(
                    r'"(?:title|name)"\s*:\s*"([^"]{4,65})"[^{}]{0,260}?"(?:price|amount)"\s*:\s*(\d{2,5})',
                    raw_js,
                )
                for raw_title, raw_price in matches:
                    title = raw_title.strip()
                    price = int(raw_price)
                    key = title.lower()
                    if key in seen or price < 250 or price > 5500:
                        continue
                    if any(kw in key for kw in keywords):
                        seen.add(key)
                        price_label = f"Rs. {price:,}"
                        discovered.append(
                            build_deal(
                                prefix=prefix,
                                brand=brand,
                                title=title,
                                category="Eatery",
                                sector="ALL",
                                area=area,
                                badge=f"{brand.upper()} • {price_label}",
                                discount_value=30,
                                max_cap=price_label,
                                valid_days=["ALL"],
                                terms=f"Official {brand} promo ({price_label}). Available for dine-in, takeaway & web/app.",
                                banks=["Walk-In"],
                                maps_query=maps_query,
                                source_url=page_url,
                            )
                        )

            # Strategy B: Server-rendered HTML cards
            for heading in soup.select("h2, h3, h4, .card-title, .menu-title"):
                text = heading.get_text(" ", strip=True)
                if not text or len(text) > 65:
                    continue
                parent_text = heading.parent.get_text(" ", strip=True) if heading.parent else ""
                price_match = re.search(r"Rs\.?\s*([\d,]+)", parent_text)
                if price_match and any(kw in text.lower() for kw in keywords):
                    key = text.lower()
                    if key not in seen:
                        seen.add(key)
                        price_label = f"Rs. {price_match.group(1)}"
                        discovered.append(
                            build_deal(
                                prefix=prefix,
                                brand=brand,
                                title=text,
                                category="Eatery",
                                sector="ALL",
                                area=area,
                                badge=f"{brand.upper()} • {price_label}",
                                discount_value=30,
                                max_cap=price_label,
                                valid_days=["ALL"],
                                terms=f"Official {brand} offer ({price_label}). Verify availability on official menu.",
                                banks=["Walk-In"],
                                maps_query=maps_query,
                                source_url=page_url,
                            )
                        )
        except Exception as exc:
            print(f"[WARN] {brand} parse skipped ({page_url}): {exc}")

    return discovered


# ------------------------------------------------------------------------------
# 1. KFC PAKISTAN
# ------------------------------------------------------------------------------
def sync_kfc() -> list[dict]:
    area = "All Islamabad Branches (F-6, F-7, F-10, F-11, I-8, I-10, G-11, Blue Area)"
    live = parse_live_html_deals(
        urls=["https://www.kfcpakistan.com/", "https://www.kfcpakistan.com/menu"],
        prefix="kfc",
        brand="KFC Pakistan",
        area=area,
        maps_query="KFC Islamabad",
        keywords=["deal", "festival", "combo", "box", "bucket", "midnight", "pickle", "value"],
    )
    if len(live) >= 3:
        return live

    baseline = [
        ("Midnight Deal 1 (Zinger + Drink)", "Rs. 520", "MIDNIGHT Rs. 520", 35, "Valid 12 AM - 3 AM across Islamabad KFC branches."),
        ("Midnight Deal 2 (2 Krunch + 2 Drinks)", "Rs. 610", "MIDNIGHT Rs. 610", 35, "Valid 12 AM - 3 AM across Islamabad KFC branches."),
        ("Krunch Combo (Krunch + Fries + Drink)", "Rs. 590", "KFC • Rs. 590", 25, "Official KFC Everyday Value combo for dine-in, takeaway & app."),
        ("Crispy Duo Box (2-Person Meal)", "Rs. 1,390", "KFC • Rs. 1,390", 30, "2-person crispy chicken & burger value box."),
        ("Family Festival 1 (4 Krunch + 4 Pcs + 1.5L)", "Rs. 2,190", "SHARING Rs. 2,190", 30, "Family sharing bundle on official KFC Pakistan menu."),
        ("Family Festival 3 (4 Zinger + 4 Pcs + 1.5L)", "Rs. 2,590", "SHARING Rs. 2,590", 30, "4 Zingers + 4 pcs Hot & Crispy + 1.5L drink."),
    ]
    return [
        build_deal("kfc", "KFC Pakistan", t, "Eatery", "ALL", area, b, score, p, ["ALL"], terms, ["Walk-In"], "KFC Islamabad", "https://www.kfcpakistan.com/menu")
        for t, p, b, score, terms in baseline
    ]


# ------------------------------------------------------------------------------
# 2. CHEEZIOUS PAKISTAN
# ------------------------------------------------------------------------------
def sync_cheezious() -> list[dict]:
    area = "Islamabad Branches (F-7 Markaz, F-10 Markaz, F-11 Markaz, I-8 Markaz, Ghouri Town)"
    live = parse_live_html_deals(
        urls=["https://cheezious.com/menu"],
        prefix="chz",
        brand="Cheezious",
        area=area,
        maps_query="Cheezious Islamabad",
        keywords=["deal", "amazing", "bundle", "platter", "pizza"],
    )
    if len(live) >= 3:
        return live

    baseline = [
        ("Small Pizza Deal (Small Pizza + Drink)", "Rs. 720", "CHEEZIOUS • Rs. 720", 25, "Any Local or Sooper small pizza + 1 regular drink (excl. tax)."),
        ("Somewhat Amazing 1 (2 Bazinga + Fries + 2 Drinks)", "Rs. 1,190", "COMBO Rs. 1,190", 30, "2 Bazinga burgers, regular fries & 2 regular drinks."),
        ("Regular Pizza Deal (Regular Pizza + 2 Drinks)", "Rs. 1,390", "CHEEZIOUS • Rs. 1,390", 28, "1 Regular Local/Sooper pizza + 2 regular soft drinks."),
        ("Large Pizza Deal (Large Pizza + 1L Drink)", "Rs. 1,900", "SHARING Rs. 1,900", 30, "1 Large Local Love/Over The Sea pizza + 1-liter drink."),
        ("Somewhat Amazing 4 (3 Bazinga + 3 Pcs + 1L Drink)", "Rs. 2,050", "FAMILY Rs. 2,050", 32, "3 Bazinga burgers, 3 pcs chicken & 1-liter drink."),
    ]
    return [
        build_deal("chz", "Cheezious", t, "Eatery", "ALL", area, b, score, p, ["ALL"], terms, ["Walk-In"], "Cheezious Islamabad", "https://cheezious.com/menu")
        for t, p, b, score, terms in baseline
    ]


# ------------------------------------------------------------------------------
# 3. BROADWAY PIZZA PAKISTAN
# ------------------------------------------------------------------------------
def sync_broadway() -> list[dict]:
    area = "Islamabad Branches (F-6 Super Market, F-10 Markaz, I-8 Markaz, Bahria)"
    live = parse_live_html_deals(
        urls=["https://www.broadwaypizza.com.pk/", "https://www.broadwaypizza.com.pk/menu"],
        prefix="bwy",
        brand="Broadway Pizza",
        area=area,
        maps_query="Broadway Pizza Islamabad",
        keywords=["wow", "deal", "box", "fiesta", "house full", "crazy", "midnight", "slice"],
    )
    if len(live) >= 3:
        return live

    baseline = [
        ("WOW Small Pizza / Calzone / Pasta Deal", "Rs. 449 - 549", "BROADWAY • Rs. 449", 33, "Single-person WOW value deal on official Broadway Pizza menu.", False),
        ("Slice Day Thursday (25% Off XXL Slice)", "Rs. 449", "25% OFF THURS", 25, "25% off 20-inch XXL pizza slice every Thursday.", False),
        ("Buy 1 Get 1 Medium Pizza", "Rs. 1,299", "BUY 1 GET 1", 50, "Get 2 Medium pizzas for Rs. 1,299 (save 50% off regular Rs. 2,598).", True),
        ("Crazy Value 2 Medium Pizzas", "Rs. 1,998", "2 MEDIUMS Rs. 1,998", 35, "Double medium pizza value bundle for dine-in, takeaway & online.", False),
        ("Exclusive Deal 4 (Large Pizza + Garlic Bread + Lava Cake)", "Rs. 2,099", "FEAST Rs. 2,099", 30, "Large pizza, 6 pcs garlic bread, choco lava cake & 2 dips.", False),
    ]
    return [
        build_deal("bwy", "Broadway Pizza", t, "Eatery", "ALL", area, b, score, p, ["Thu"] if "Thursday" in t else ["ALL"], terms, ["Walk-In"], "Broadway Pizza Islamabad", "https://www.broadwaypizza.com.pk/menu", is_bogo=bogo)
        for t, p, b, score, terms, bogo in baseline
    ]


# ------------------------------------------------------------------------------
# 4. MCDONALD'S PAKISTAN
# ------------------------------------------------------------------------------
def sync_mcdonalds() -> list[dict]:
    area = "Islamabad Branches (F-9 Park, F-7 Jinnah Super, Centaurus, I-8, G-11)"
    live = parse_live_html_deals(
        urls=["https://www.mcdonalds.com.pk/", "https://www.mcdonalds.com.pk/full-menu/"],
        prefix="mcd",
        brand="McDonald's PK",
        area=area,
        maps_query="McDonalds Islamabad",
        keywords=["mcsavers", "deal", "fest", "trio", "bucket", "brew", "value"],
    )
    if len(live) >= 3:
        return live

    baseline = [
        ("McSavers Mix & Match (Main + Side)", "Rs. 500", "MCD • Rs. 500", 25, "Choose 1 main burger/wrap + 1 side for Rs. 500."),
        ("Double Spicy Grilled Chicken Chapli Deal", "Rs. 500", "2 BURGERS Rs. 500", 35, "2 Spicy Grilled Chicken Chapli burgers for Rs. 500 (+Rs. 100 drink)."),
        ("McCafe Coffee + Strawberry Custard Pie", "Rs. 750", "MCCAFE Rs. 750", 25, "8oz Cappuccino or Latte paired with Strawberry Custard Pie."),
        ("McCafe Brew for Two (2 Coffees)", "Rs. 900", "2 COFFEES Rs. 900", 30, "Two 8oz Cappuccino or Latte coffees for Rs. 900."),
        ("Appy Deals Daily App Exclusive", "App Exclusive", "APP DEAL", 30, "Daily rotating burger & meal discounts inside the official McDonald's PK App."),
    ]
    return [
        build_deal("mcd", "McDonald's PK", t, "Cafe" if "McCafe" in t else "Eatery", "ALL", area, b, score, p, ["ALL"], terms, ["Walk-In"], "McDonalds Islamabad", "https://www.mcdonalds.com.pk/our-app/")
        for t, p, b, score, terms in baseline
    ]


# ------------------------------------------------------------------------------
# 5. ISLAMABAD BANK & WALLET ALLIANCES (VERIFIED PORTAL OFFERS)
# ------------------------------------------------------------------------------
def sync_bank_alliances() -> list[dict]:
    bank_deals = [
        build_deal(
            prefix="bnk",
            brand="Cheezious",
            title="Bank of Khyber 50% Card Discount",
            category="Eatery",
            sector="ALL",
            area="All Islamabad Cheezious Branches",
            badge="50% OFF • BOK",
            discount_value=50,
            max_cap="Max Rs. 1,500",
            valid_days=["Mon", "Tue"],
            terms="50% off in-branch dine-in & takeaway on Bank of Khyber Mastercard Debit Card (Mon-Tue).",
            banks=["Walk-In"],
            maps_query="Cheezious Islamabad",
            source_url="https://cheezious.com/",
        ),
        build_deal(
            prefix="bnk",
            brand="Howdy Islamabad",
            title="HBL & UBL Weekday Dining Discount",
            category="Eatery",
            sector="F-7",
            area="Gol Market, F-7/3",
            badge="40% OFF • HBL/UBL",
            discount_value=40,
            max_cap="Max Rs. 3,000",
            valid_days=["Mon", "Tue", "Wed"],
            terms="Up to 40% off dine-in menu on HBL Platinum/World & UBL Signature cards.",
            banks=["HBL", "UBL"],
            maps_query="Howdy F-7 Islamabad",
            source_url="https://www.hbl.com/personal/cards/deals-and-discounts",
        ),
        build_deal(
            prefix="bnk",
            brand="Kabul Restaurant",
            title="Meezan & Alfalah Dining Alliance",
            category="Eatery",
            sector="F-7",
            area="Jinnah Super, F-7 Markaz",
            badge="30% OFF • CARDS",
            discount_value=30,
            max_cap="Max Rs. 2,500",
            valid_days=["Mon", "Tue", "Wed", "Thu"],
            terms="30% off total dine-in bill on Meezan Platinum, HBL & Bank Alfalah cards.",
            banks=["HBL", "Meezan", "Alfalah"],
            maps_query="Kabul Restaurant F-7 Islamabad",
            source_url="https://www.meezanbank.com/card-discounts/",
        ),
        build_deal(
            prefix="bnk",
            brand="Chaaye Khana",
            title="Meezan, Alfalah & NayaPay Cafe Offer",
            category="Cafe",
            sector="F-6",
            area="Super Market, F-6 & F-11",
            badge="20% OFF • CAFE",
            discount_value=20,
            max_cap="Max Rs. 1,500",
            valid_days=["ALL"],
            terms="20% off breakfast & evening tea combos via Meezan, Bank Alfalah & NayaPay.",
            banks=["Meezan", "Alfalah", "NayaPay"],
            maps_query="Chaaye Khana F-6 Islamabad",
            source_url="https://www.bankalfalah.com/personal-banking/cards/orbit-rewards-discounts/",
        ),
        build_deal(
            prefix="bnk",
            brand="Second Cup Coffee",
            title="HBL & SadaPay Happy Hour BOGO",
            category="Cafe",
            sector="G-11",
            area="G-11 Markaz & F-7 Islamabad",
            badge="BUY 1 GET 1",
            discount_value=50,
            max_cap="Medium Coffees",
            valid_days=["Mon", "Tue", "Wed", "Thu", "Fri"],
            terms="Buy 1 Get 1 Free on medium hot & iced coffees (2 PM - 5 PM).",
            banks=["HBL", "SadaPay", "Walk-In"],
            maps_query="Second Cup G-11 Islamabad",
            source_url="https://www.hbl.com/personal/cards/deals-and-discounts",
            is_bogo=True,
        ),
    ]
    return bank_deals


def push_to_sheet(source_key: str, deals: list[dict]):
    if not deals:
        print(f"[SKIP] Empty deal list for {source_key}.")
        return

    payload = {
        "secret": SYNC_SECRET,
        "sourceKey": source_key,
        "deals": deals,
    }
    res = requests.post(APPS_SCRIPT_URL, json=payload, timeout=25)
    print(f"[SYNC] {source_key} ({len(deals)} deals) -> {res.status_code}: {res.text}")

def sync_bakeries_isb() -> list[dict]:
    """
    Official Islamabad bakery & dessert deals (Layers, Tehzeeb, Sugareve, Burning Brownie)
    including bank card alliances and combo offers.
    """
    bakery_items = [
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
            "Layers Bakeshop — 3-Piece Sundae / Brownie Box",
            "Cafe",
            "ALL",
            "Layers Islamabad (F-7, F-10, F-11, I-8)",
            "COMBO Rs. 1,150",
            15,
            "Save Rs. 200",
            ["ALL"],
            "Cash: Rs. 1,150 combo | Card: Extra 15% off with SadaPay / NayaPay.",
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
            "Sugareve — Custom Cakes & Desserts",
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
            "https://instagram.com"
        ),
        (
            "Burning Brownie — Dessert & Coffee Deal",
            "Cafe",
            "F-7",
            "Beverly Centre F-6, F-7, F-11",
            "30% OFF",
            30,
            "Max Rs. 1,800",
            ["Mon", "Tue", "Wed"],
            "Cash: Full Price | Card: 30% off NY cheesecakes & specialty coffee on HBL Platinum/Gold.",
            ["HBL"],
            "Burning Brownie Islamabad",
            "https://burningbrownie.com"
        ),
    ]

    deals = []
    for title, cat, sector, area, badge, val, cap, days, terms, banks, mq, url in bakery_items:
        deals.append({
            "id": make_deal_id("bakery", title),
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




if __name__ == "__main__":
    sources = {
        "KFC_PK": sync_kfc(),
        "CHEEZIOUS_PK": sync_cheezious(),
        "BROADWAY_PK": sync_broadway(),
        "MCD_PK": sync_mcdonalds(),
        "BANK_ISB": sync_bank_alliances(),
    }
    for key, items in sources.items():
        push_to_sheet(key, items)
        push_to_sheet("BAKERY_ISB", sync_bakeries_isb())

