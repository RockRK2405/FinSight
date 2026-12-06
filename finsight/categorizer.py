"""Rule-based transaction categorization and merchant extraction.

Rules are ordered. The first category with a matching keyword wins, so
specific brands come before generic words ("amazon prime" is Entertainment
before "amazon" is Shopping, and "upi" transfers come last). Keywords match
whole words in the normalized description. A trailing "*" makes a keyword a
prefix match ("mcdonald*" matches "McDonalds").
"""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Optional

EXPENSE_RULES: list[tuple[str, list[str]]] = [
    ("Credit Card Payment", ["credit card", "cc payment", "cc bill", "card bill", "cred club", "cred",
                             "amex", "creditcard", "credit card bill",
                             # Card autopay mandates: "CC 000…7316 AUTOPAY SI-TAD" (total / minimum amount due)
                             "cc autopay", "autopay si tad", "autopay si mad", "si tad", "si mad"]),
    ("Entertainment", ["netflix", "spotify", "prime video", "amazon prime", "hotstar", "disney*", "youtube premium",
                       "youtube", "apple music", "apple com bill", "itunes", "zee5", "sonyliv", "jiocinema",
                       "bookmyshow", "pvr", "inox", "cinema", "cinemas", "movie", "movies", "theatre", "concert",
                       "steam", "playstation", "xbox", "hbo", "hulu", "gaana", "wynk", "audible", "kindle",
                       "subscription", "gaming", "nintendo"]),
    ("Investments", ["sip", "mutual fund", "mutual funds", "zerodha", "groww", "upstox", "kuvera", "angel one",
                     "paytm money", "coin by zerodha", "nps", "ppf", "fixed deposit", "recurring deposit",
                     "demat", "vanguard", "robinhood", "etoro", "investment", "indmoney", "smallcase", "mf purchase"]),
    ("Insurance", ["insurance", "lic", "policy", "premium", "hdfc life", "icici pru*", "max life", "star health",
                   "acko", "digit insurance", "policybazaar", "sbi life", "bajaj allianz", "niva bupa"]),
    ("Loans & EMI", ["emi", "loan", "mortgage", "home loan", "car loan", "personal loan", "bajaj finance",
                     "bajaj finserv", "loan repayment", "lending", "nbfc"]),
    ("Rent & Housing", ["rent", "house rent", "landlord", "nobroker", "maintenance", "society", "apartment",
                        "lease", "housing", "nestaway", "property management"]),
    ("Food & Dining", ["zomato", "swiggy", "starbucks", "mcdonald*", "kfc", "domino*", "pizza*", "burger*",
                       "cafe", "coffee", "restaurant*", "eatery", "dining", "subway", "dunkin*", "chaayos",
                       "haldiram*", "barista", "bistro", "bakery", "uber eats", "ubereats", "doordash",
                       "grubhub", "deliveroo", "chipotle", "taco bell", "wendy*", "costa coffee", "ccd",
                       "biryani", "dhaba", "food", "foods", "eats", "kitchen", "canteen", "juice", "tea",
                       "chai*", "baskin", "eatsure", "faasos", "behrouz", "box8", "freshmenu", "dine*",
                       "sweets", "sweet shop", "sweet mart", "mithai*", "halwai", "bakers", "chitale", "bikanervala"]),
    ("Groceries", ["grocery", "groceries", "supermarket", "bigbasket", "big basket", "blinkit", "grofers",
                   "zepto", "instamart", "jiomart", "dmart", "d mart", "reliance fresh", "reliance smart",
                   "more retail", "spencer*", "nature s basket", "kroger", "whole foods", "trader joe*", "aldi",
                   "lidl", "tesco", "sainsbury*", "safeway", "costco", "walmart", "kirana", "provision*",
                   "vegetable*", "fruits", "dairy", "milk", "country delight", "milkbasket", "ratnadeep"]),
    ("Transport", ["uber", "ola", "olacabs", "rapido", "lyft", "taxi", "cab", "cabs", "metro", "petrol", "fuel",
                   "diesel", "hpcl", "bpcl", "iocl", "indian oil", "bharat petroleum", "hp petrol", "shell",
                   "fastag", "parking", "toll", "namma yatri", "blablacar", "bus pass", "ev charging",
                   "auto rickshaw", "yulu", "bounce", "transit"]),
    ("Travel", ["flight", "flights", "airline*", "airways", "indigo", "air india", "vistara", "spicejet", "akasa",
                "emirates", "irctc", "railway*", "train", "makemytrip", "make my trip", "goibibo", "cleartrip",
                "yatra", "booking com", "airbnb", "oyo", "hotel*", "expedia", "agoda", "trivago", "redbus",
                "travel*", "ixigo", "holiday", "resort", "easemytrip"]),
    ("Bills & Utilities", ["electricity", "electric", "power bill", "water bill", "water", "gas bill", "piped gas",
                           "lpg", "indane", "hp gas", "bharat gas", "igl", "mgl", "bescom", "tneb", "msedcl",
                           "tata power", "adani electricity", "bses", "kseb", "broadband", "internet", "wifi",
                           "jio", "airtel", "vodafone", "vi", "bsnl", "act fibernet", "hathway", "recharge",
                           "mobile bill", "postpaid", "prepaid", "dth", "tata sky", "tata play", "dish tv",
                           "utility", "utilities", "bill payment", "bbps", "billpay", "phone bill", "comcast",
                           "verizon", "at t", "t mobile"]),
    ("Health & Fitness", ["gym", "fitness", "cult fit", "cultfit", "cult", "yoga", "pharmacy", "pharma*", "apollo",
                          "medplus", "netmeds", "pharmeasy", "1mg", "hospital*", "clinic", "doctor", "medical*",
                          "health*", "diagnostic*", "lab", "labs", "dental", "dentist", "chemist", "cvs",
                          "walgreens", "practo", "physio*", "healthifyme", "medicine*"]),
    ("Shopping", ["amazon", "amzn", "flipkart", "myntra", "ajio", "meesho", "nykaa", "snapdeal", "tata cliq",
                  "tatacliq", "ebay", "etsy", "target", "ikea", "decathlon", "lifestyle", "westside",
                  "shoppers stop", "zara", "uniqlo", "h m", "mall", "store", "stores", "shop", "shopping",
                  "online shopping", "croma", "reliance digital", "vijay sales", "apple store", "best buy",
                  "pantaloons", "max fashion", "lenskart", "firstcry", "boat", "retail", "mart", "trends",
                  "tanishq", "malabar gold", "kalyan jewellers", "caratlane", "bluestone", "jewel*"]),
    ("Education", ["school", "college", "university", "tuition", "course", "courses", "udemy", "coursera",
                   "byju*", "unacademy", "upgrad", "simplilearn", "books", "bookstore", "education", "exam",
                   "academy", "classes", "coaching", "edx", "skillshare"]),
    ("Personal Care", ["salon", "spa", "barber", "parlour", "parlor", "urban company", "urbanclap", "grooming",
                       "cosmetic*", "beauty"]),
    ("Fees & Charges", ["bank charge*", "charges", "charge", "fee", "fees", "service charge", "sms charge*",
                        "annual fee", "penalty", "late fee", "min bal", "non maintenance", "processing fee",
                        "debit card fee", "amc", "gst on", "chrgs", "chg"]),
    ("Taxes", ["tax", "income tax", "advance tax", "tds", "gst payment", "property tax", "challan", "irs"]),
    ("Donations", ["donation", "donations", "charity", "temple", "ngo", "give india", "giveindia", "church",
                   "mosque", "gurudwara", "trust"]),
    ("Cash Withdrawal", ["atm", "cash withdrawal", "cash wdl", "atw", "nwd", "cwdr", "cash", "atm wdl", "self"]),
    ("Transfers", ["upi", "imps", "neft", "rtgs", "transfer", "trf", "sent to", "paid to", "p2p", "gpay",
                   "google pay", "phonepe", "paytm", "bhim", "zelle", "venmo", "wise", "remittance", "fund transfer",
                   "ib funds", "mb funds"]),
]

INCOME_RULES: list[tuple[str, list[str]]] = [
    ("Salary", ["salary", "salaries", "payroll", "sal", "wages", "stipend", "paycheck", "pay credit",
                "bonus", "incentive", "remuneration", "direct dep*"]),
    ("Interest & Dividends", ["interest", "int pd", "int cr", "int credit", "int paid", "sb int", "dividend*",
                              "div"]),
    ("Refunds & Cashback", ["refund*", "cashback", "cash back", "reversal", "reversed", "chargeback", "rev",
                            "return", "returned"]),
    ("Investment Returns", ["redemption", "redeem*", "mf redemption", "maturity", "sold", "sell", "zerodha",
                            "groww", "upstox"]),
    ("Business & Freelance", ["invoice", "client", "consulting", "freelance", "upwork", "fiverr", "stripe",
                              "razorpay", "payout", "commission", "royalty"]),
    ("Rental Income", ["rent received", "rental", "rent"]),
    ("Cash Deposit", ["cash deposit", "cash dep", "cdm", "by cash", "cash"]),
    ("Transfers In", ["upi", "imps", "neft", "rtgs", "transfer", "trf", "received", "from", "deposit", "gpay",
                      "phonepe", "paytm", "zelle", "venmo", "ib funds", "mb funds"]),
]

_REFUNDING_CATEGORIES = {"Shopping", "Food & Dining", "Groceries", "Travel", "Transport", "Entertainment",
                         "Bills & Utilities", "Health & Fitness", "Education", "Personal Care"}

OTHER_EXPENSE = "Other"
OTHER_INCOME = "Other Income"

EXPENSE_CATEGORIES = [c for c, _ in EXPENSE_RULES] + [OTHER_EXPENSE]
INCOME_CATEGORIES = [c for c, _ in INCOME_RULES] + [OTHER_INCOME]

# Keywords that are brand names: used as the display merchant when matched.
BRAND_DISPLAY = {
    "mcdonald*": "McDonald's", "domino*": "Domino's", "dunkin*": "Dunkin'", "kfc": "KFC", "pvr": "PVR",
    "inox": "INOX", "irctc": "IRCTC", "lic": "LIC", "oyo": "OYO", "hpcl": "HPCL", "bpcl": "BPCL", "iocl": "IOCL",
    "igl": "IGL", "mgl": "MGL", "bescom": "BESCOM", "tneb": "TNEB", "msedcl": "MSEDCL", "bses": "BSES",
    "kseb": "KSEB", "bsnl": "BSNL", "ccd": "Café Coffee Day", "cvs": "CVS", "1mg": "Tata 1mg", "dmart": "DMart",
    "d mart": "DMart", "amzn": "Amazon", "bigbasket": "BigBasket", "big basket": "BigBasket", "jiomart": "JioMart",
    "pharmeasy": "PharmEasy", "makemytrip": "MakeMyTrip", "make my trip": "MakeMyTrip", "bookmyshow": "BookMyShow",
    "youtube": "YouTube", "youtube premium": "YouTube Premium", "sonyliv": "SonyLIV", "jiocinema": "JioCinema",
    "zee5": "ZEE5", "phonepe": "PhonePe", "gpay": "Google Pay", "cultfit": "Cult.fit", "cult fit": "Cult.fit",
    "cult": "Cult.fit", "tata cliq": "Tata CLiQ", "tatacliq": "Tata CLiQ", "ola": "Ola", "olacabs": "Ola",
    "uber eats": "Uber Eats", "ubereats": "Uber Eats", "airbnb": "Airbnb", "spicejet": "SpiceJet",
    "indigo": "IndiGo", "air india": "Air India", "hdfc life": "HDFC Life", "icici pru*": "ICICI Prudential",
    "act fibernet": "ACT Fibernet", "tata play": "Tata Play", "tata sky": "Tata Play", "dish tv": "Dish TV",
    "apple com bill": "Apple", "itunes": "Apple", "amazon prime": "Amazon Prime", "prime video": "Prime Video",
    "disney*": "Disney+ Hotstar", "hotstar": "Disney+ Hotstar", "goibibo": "Goibibo", "cleartrip": "Cleartrip",
    "redbus": "redBus", "ixigo": "ixigo", "easemytrip": "EaseMyTrip", "nykaa": "Nykaa", "ajio": "AJIO",
    "h m": "H&M", "zara": "Zara", "urban company": "Urban Company", "indmoney": "INDmoney",
    "paytm money": "Paytm Money", "angel one": "Angel One", "star health": "Star Health", "acko": "ACKO",
    "policybazaar": "Policybazaar", "nobroker": "NoBroker", "bajaj finance": "Bajaj Finance",
    "bajaj finserv": "Bajaj Finserv", "medplus": "MedPlus", "netmeds": "Netmeds", "apollo": "Apollo",
    "practo": "Practo", "rapido": "Rapido", "namma yatri": "Namma Yatri", "fastag": "FASTag",
    "reliance digital": "Reliance Digital", "reliance fresh": "Reliance Fresh", "croma": "Croma",
    "decathlon": "Decathlon", "ikea": "IKEA", "lenskart": "Lenskart", "firstcry": "FirstCry", "boat": "boAt",
}
_BRANDS = {
    "chitale", "bikanervala", "tanishq", "malabar gold", "kalyan jewellers", "caratlane", "bluestone",
    "zomato", "swiggy", "starbucks", "mcdonald*", "kfc", "domino*", "subway", "dunkin*", "chaayos", "haldiram*",
    "chipotle", "doordash", "grubhub", "deliveroo", "uber eats", "ubereats", "ccd", "eatsure", "faasos", "behrouz",
    "box8", "freshmenu", "baskin", "bigbasket", "big basket", "blinkit", "grofers", "zepto", "instamart", "jiomart",
    "dmart", "d mart", "kroger", "whole foods", "aldi", "lidl", "tesco", "costco", "walmart", "safeway",
    "country delight", "milkbasket", "amazon", "amzn", "flipkart", "myntra", "ajio", "meesho", "nykaa", "snapdeal",
    "tata cliq", "tatacliq", "ebay", "etsy", "target", "ikea", "decathlon", "zara", "uniqlo", "h m", "croma",
    "reliance digital", "lenskart", "firstcry", "boat", "uber", "ola", "olacabs", "rapido", "lyft", "hpcl", "bpcl",
    "iocl", "indian oil", "shell", "fastag", "namma yatri", "yulu", "indigo", "air india", "vistara", "spicejet",
    "akasa", "emirates", "irctc", "makemytrip", "make my trip", "goibibo", "cleartrip", "airbnb", "oyo", "expedia",
    "agoda", "redbus", "ixigo", "easemytrip", "netflix", "spotify", "prime video", "amazon prime", "hotstar",
    "disney*", "youtube premium", "youtube", "apple music", "apple com bill", "itunes", "zee5", "sonyliv",
    "jiocinema", "bookmyshow", "pvr", "inox", "steam", "playstation", "xbox", "audible", "gaana", "wynk",
    "bescom", "tneb", "msedcl", "tata power", "adani electricity", "bses", "kseb", "igl", "mgl", "jio", "airtel",
    "vodafone", "bsnl", "act fibernet", "hathway", "tata sky", "tata play", "dish tv", "indane", "cultfit",
    "cult fit", "cult", "apollo", "medplus", "netmeds", "pharmeasy", "1mg", "practo", "cvs", "walgreens",
    "zerodha", "groww", "upstox", "kuvera", "angel one", "paytm money", "indmoney", "smallcase", "lic", "hdfc life",
    "icici pru*", "max life", "star health", "acko", "policybazaar", "sbi life", "bajaj finance", "bajaj finserv",
    "nobroker", "udemy", "coursera", "byju*", "unacademy", "upgrad", "urban company", "cred", "irctc", "pantaloons",
    "westside", "lifestyle", "shoppers stop", "vijay sales", "reliance fresh", "ratnadeep", "spencer*",
}

_NOISE_TOKENS = {
    "upi", "imps", "neft", "rtgs", "pos", "ach", "nach", "ecs", "dr", "cr", "txn", "ref", "refno", "p2a", "p2m",
    "ib", "mb", "ecom", "payment", "pmt", "paid", "to", "from", "by", "transfer", "trf", "debit", "credit", "card",
    "purchase", "vps", "vin", "mmt", "bil", "billpay", "onl", "inb", "the", "a", "via", "towards", "for", "ltd",
    "pvt", "private", "limited", "inc", "llc", "co", "india", "in", "com", "www", "online", "net", "sent", "using",
    "upi intent", "collect", "request", "mandate", "autopay", "si", "na", "pay", "bbps", "bil", "billdesk",
    "xx", "atm", "wdl", "nfs", "cms", "fuel", "station",
}
_IFSC = re.compile(r"^[a-z]{4}0[a-z0-9]{6}$")
_BANK_CODE = re.compile(r"^(hdfc|icic|sbin|utib|yesb|kkbk|punb|barb|cnrb|idib|ubin|indb|idfb|axis|kotak|paytm|ybl|okhdfcbank|oksbi|okaxis|okicici|apl|ibl|axl)$")


_RULE_SETS = {id(EXPENSE_RULES): EXPENSE_RULES, id(INCOME_RULES): INCOME_RULES}


def _normalize(text: str) -> str:
    return " " + re.sub(r"[^a-z0-9]+", " ", text.lower()).strip() + " "


@lru_cache(maxsize=None)
def _pattern(keyword: str) -> re.Pattern[str]:
    if keyword.endswith("*"):
        return re.compile(r" " + re.escape(keyword[:-1]))
    return re.compile(r" " + re.escape(keyword) + r" ")


@lru_cache(maxsize=None)
def _ordered(rules_id: int) -> list[tuple[str, str]]:
    """Brand keywords first (in rule order), then generic words.

    A brand is more specific than a generic word: "FLIPKART INTERNET" is
    Shopping, not Bills & Utilities because of "internet".
    """
    rules = _RULE_SETS[rules_id]
    pairs = [(category, kw) for category, keywords in rules for kw in keywords]
    return [p for p in pairs if p[1] in _BRANDS] + [p for p in pairs if p[1] not in _BRANDS]


def _match(rules: list[tuple[str, list[str]]], text: str) -> tuple[Optional[str], Optional[str]]:
    for category, kw in _ordered(id(rules)):
        if _pattern(kw).search(text):
            return category, kw
    return None, None


def categorize(description: str, amount: float) -> tuple[str, Optional[str]]:
    """Return (category, matched_keyword)."""
    text = _normalize(description)
    if amount < 0:
        category, kw = _match(EXPENSE_RULES, text)
        return category or OTHER_EXPENSE, kw
    category, kw = _match(INCOME_RULES, text)
    if category is None:
        # Money coming *from* a shop or restaurant is almost always a refund.
        merchant_category, kw = _match(EXPENSE_RULES, text)
        if merchant_category in _REFUNDING_CATEGORIES:
            category = "Refunds & Cashback"
    return category or OTHER_INCOME, kw


def _brand_name(keyword: str) -> str:
    if keyword in BRAND_DISPLAY:
        return BRAND_DISPLAY[keyword]
    return keyword.rstrip("*").title()


GENERIC_MERCHANTS = {
    "Credit Card Payment": "Credit Card Bill",
    "Cash Withdrawal": "ATM / Cash",
    "Fees & Charges": "Bank Charges",
    "Interest & Dividends": "Interest",
    "Taxes": "Tax Payment",
    "Cash Deposit": "Cash Deposit",
}


def extract_merchant(description: str, matched_keyword: Optional[str] = None, category: Optional[str] = None) -> str:
    """Return a short, stable merchant label used for grouping and recurring detection."""
    if matched_keyword and matched_keyword in _BRANDS:
        return _brand_name(matched_keyword)
    if category in GENERIC_MERCHANTS:
        return GENERIC_MERCHANTS[category]

    parts = re.split(r"[/|\\:*#~\-_@]+|\s{2,}", description)
    for part in parts:
        words = [w for w in re.split(r"[^A-Za-z0-9&.']+", part) if w]
        cleaned = [
            w for w in words
            if w.lower().strip(".") not in _NOISE_TOKENS
            and not _IFSC.match(w.lower())
            and not _BANK_CODE.match(w.lower())
            and sum(ch.isdigit() for ch in w) < max(2, len(w) // 2)
        ]
        if cleaned and sum(len(w) for w in cleaned) >= 3:
            label = " ".join(cleaned[:3]).strip(" .'")
            return label.title() if label.isupper() or label.islower() else label
    return description.strip()[:40] or "Unknown"
