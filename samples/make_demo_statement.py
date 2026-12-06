"""Build a demo bank statement (PDF + CSV) for trying FinSight with a file upload.

The bank, the customer and the account are fictional. Merchant names appear the
way they do in real Indian statement narrations. The output is deterministic.

    python samples/make_demo_statement.py      # needs reportlab (requirements-dev.txt)
"""

from __future__ import annotations

import csv
import datetime as dt
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
PDF_PATH = os.path.join(HERE, "demo_bank_statement.pdf")
CSV_PATH = os.path.join(HERE, "demo_bank_statement.csv")

BANK = "FinSight Demo Bank"
CUSTOMER = "AARAV KAPOOR"
ADDRESS = ["FLAT 402, DEMO RESIDENCY", "BANER ROAD, BANER", "PUNE 411045, MAHARASHTRA"]
ACCOUNT = "50100XXXX7316"
CARD = "512967XXXXXX7316"
IFSC = "FSDB0000101"
PERIOD = (dt.date(2026, 9, 1), dt.date(2026, 11, 30))
OPENING_BALANCE = 86_420.55
HEADERS = ["Date", "Narration", "Chq./Ref.No.", "Value Dt", "Withdrawal Amt.", "Deposit Amt.", "Closing Balance"]


def build_transactions(seed: int = 2026) -> list[dict]:
    rng = random.Random(seed)
    events: list[tuple[dt.date, str, float]] = []

    def ref() -> str:
        return str(rng.randint(10**11, 10**12 - 1))

    def upi(name: str, vpa: str, note: str = "PAYMENT FROM PHONE") -> str:
        return f"UPI-{name}-{vpa}-YESB0YBLUPI-{ref()}-{note}"

    def add(day: dt.date, narration: str, amount: float) -> None:
        events.append((day, narration, round(amount, 2)))

    for month in (9, 10, 11):
        d = lambda day: dt.date(2026, month, day)  # noqa: E731
        mon = d(1).strftime("%b").upper()
        # Fixed monthly items
        add(d(1), f"NEFT CR-HDFC0000240-NOVA SOFTWORKS PVT LTD-SALARY {mon} 2026-N{ref()}", 92_500)
        add(d(2), f"IMPS-{ref()}-MR SURESH PATIL-HDFC-XXXXXX4410-FLAT 402 RENT {mon}", -24_000)
        add(d(5), f"ACH D- ZERODHA BROKING LTD-SIP {ref()[:7]}", -12_000)
        add(d(6), upi("YOUTUBE PREMIUM", "GOOGLEPLAY@AXISBANK", "MANDATE EXECUTE"), -149)
        add(d(8), upi("RELIANCE JIO", "JIOMOBILITY@HDFCBANK", "MOBILE RECHARGE"), -349)
        add(d(11), f"BIL/ONL/{ref()}/MSEDCL/MSEDCL ELECTRICITY BILL", -rng.choice([1_284.0, 1_517.0, 1_396.0]))
        add(d(14), f"POS {CARD} CULTFIT HEALTHIFYME", -1_299)
        add(d(16), upi("TATA PLAY", "TATAPLAY@HDFCBANK", "DTH RECHARGE"), -399)
        add(d(19), f"CC 000{CARD} AUTOPAY SI-TAD", -rng.choice([9_870.0, 13_455.0, 21_360.0]))
        add(d(22), f"POS {CARD} DISNEY HOTSTAR", -299)
        for _ in range(2):
            add(d(rng.randint(3, 27)), f"ATM WDL-{CARD}-S1ANPN12-BANER PUNE", -rng.choice([2_000, 3_000, 4_000]))

        # Everyday spending
        for _ in range(rng.randint(9, 12)):
            name, vpa = rng.choice([("SWIGGY", "SWIGGY8@YBL"), ("ZOMATO", "ZOMATO.ORDER@ICICI"),
                                    ("CHAAYOS", "CHAAYOS@HDFCBANK"), ("DOMINOS PIZZA", "DOMINOS@AXISBANK")])
            add(d(rng.randint(1, 28)), upi(name, vpa), -rng.randrange(160, 1_100, 10))
        for _ in range(rng.randint(4, 6)):
            name, vpa = rng.choice([("DMART", "DMARTPUNE@YBL"), ("BLINKIT", "BLINKIT.PAYU@HDFCBANK"),
                                    ("ZEPTO", "ZEPTOMARKETPLACE@YBL"), ("BIGBASKET", "BIGBASKET@ICICI")])
            add(d(rng.randint(1, 28)), upi(name, vpa), -rng.randrange(420, 3_200, 10))
        for _ in range(rng.randint(6, 9)):
            name, vpa = rng.choice([("UBER INDIA", "UBER.RIDES@AXISBANK"), ("OLA CABS", "OLACABS@YBL"),
                                    ("RAPIDO", "RAPIDO@AXISBANK"), ("PUNE METRO", "PUNEMETRO@SBI")])
            add(d(rng.randint(1, 28)), upi(name, vpa), -rng.randrange(40, 520, 5))
        add(d(rng.randint(2, 27)), f"POS {CARD} INDIAN OIL BANER", -rng.choice([1_800.0, 2_000.0, 2_500.0]))
        for _ in range(rng.randint(2, 3)):
            name, vpa = rng.choice([("AMAZON PAY INDIA", "AMAZONPAY@APL"), ("FLIPKART INTERNET", "FLIPKART@AXISBANK"),
                                    ("MYNTRA DESIGNS", "MYNTRA@ICICI"), ("DECATHLON SPORTS", "DECATHLON@HDFCBANK")])
            add(d(rng.randint(1, 28)), upi(name, vpa), -rng.choice([599.0, 1_049.0, 1_899.0, 2_799.0, 4_499.0]))
        add(d(rng.randint(1, 28)), upi("ROHIT DESHMUKH", "ROHIT.D@OKICICI", "DINNER SPLIT"), -rng.randrange(450, 1_600, 50))
        add(d(rng.randint(1, 28)), upi("APOLLO PHARMACY", "APOLLOPHARMACY@YBL"), -rng.randrange(180, 1_400, 10))

    sep = lambda day: dt.date(2026, 9, day)  # noqa: E731
    oct_ = lambda day: dt.date(2026, 10, day)  # noqa: E731
    nov = lambda day: dt.date(2026, 11, day)  # noqa: E731

    # One-offs that make the three months different
    add(sep(9), upi("ANANYA DESIGNS", "ANANYA.D@OKAXIS", "LOGO DESIGN FREELANCE"), 15_000)
    add(sep(13), upi("BOOKMYSHOW", "BOOKMYSHOW@ICICI"), -760)
    add(sep(24), f"REFUND-AMAZON PAY INDIA-ORDER 407-{ref()[:7]}", 1_049)
    add(sep(30), "CREDIT INTEREST CAPITALISED", 612.40)
    add(sep(30), "SMS CHARGES FOR QTR JUL-SEP 26", -15)
    add(sep(30), "GST ON SMS CHARGES", -2.70)
    add(oct_(4), f"ACH D- LIC OF INDIA-PREMIUM {ref()[:7]}", -6_850)
    add(oct_(10), f"POS {CARD} PVR INOX PHOENIX MALL", -1_120)
    add(oct_(17), f"IRCTC-{ref()}-PUNE TO NAGPUR TRAIN TICKET", -2_385)
    add(oct_(21), upi("PRACTO TECHNOLOGIES", "PRACTO@AXISBANK", "DOCTOR CONSULTATION"), -500)
    add(oct_(25), upi("CASHBACK", "CRED.CLUB@AXISBANK", "CASHBACK CREDIT"), 250)
    add(nov(3), f"NEFT CR-HDFC0000240-NOVA SOFTWORKS PVT LTD-DIWALI BONUS 2026-N{ref()}", 40_000)
    add(nov(4), f"POS {CARD} INDIGO AIRLINES", -8_640)
    add(nov(5), upi("TANISHQ JEWELLERS", "TANISHQ@HDFCBANK", "DIWALI GIFT"), -18_500)
    add(nov(6), upi("MYNTRA DESIGNS", "MYNTRA@ICICI", "DIWALI SALE"), -5_297)
    add(nov(7), upi("CHITALE BANDHU", "CHITALE@SBI", "SWEETS"), -1_640)
    add(nov(15), upi("ANANYA DESIGNS", "ANANYA.D@OKAXIS", "BROCHURE FREELANCE"), 12_000)
    add(nov(26), upi("AMAZON PAY INDIA", "AMAZONPAY@APL", "PRIME ANNUAL"), -1_499)

    # Credits first within a day, like most banks print them.
    events.sort(key=lambda e: (e[0], e[2] < 0))
    balance = OPENING_BALANCE
    rows = []
    for day, narration, amount in events:
        balance = round(balance + amount, 2)
        rows.append({"date": day, "narration": narration, "ref": _ref_for(narration, rng),
                     "amount": amount, "balance": balance})
    return rows


def _ref_for(narration: str, rng: random.Random) -> str:
    return f"{rng.randint(10**15, 10**16 - 1):016d}" if not narration.startswith(("CREDIT INTEREST", "SMS", "GST")) else ""


def inr(value: float) -> str:
    """Indian digit grouping: 1,23,456.78."""
    whole, frac = f"{abs(value):.2f}".split(".")
    head, tail = whole[:-3], whole[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    return ",".join(groups + [tail]) + "." + frac


def write_csv(rows: list[dict], path: str = CSV_PATH) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(HEADERS)
        for r in rows:
            day = r["date"].strftime("%d/%m/%y")
            writer.writerow([day, r["narration"], r["ref"], day,
                             f"{-r['amount']:.2f}" if r["amount"] < 0 else "",
                             f"{r['amount']:.2f}" if r["amount"] > 0 else "",
                             f"{r['balance']:.2f}"])


def write_pdf(rows: list[dict], path: str = PDF_PATH) -> None:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    navy, grey, light = colors.HexColor("#123b6d"), colors.HexColor("#5b6472"), colors.HexColor("#eef3f9")
    body = ParagraphStyle("body", fontName="Helvetica", fontSize=7.4, leading=9)
    small = ParagraphStyle("small", parent=body, fontSize=7.6, leading=10, textColor=grey)
    label = ParagraphStyle("label", parent=body, fontSize=8.2, leading=11)

    debits = [r for r in rows if r["amount"] < 0]
    credits = [r for r in rows if r["amount"] > 0]
    closing = rows[-1]["balance"]
    fmt = lambda d: d.strftime("%d/%m/%Y")  # noqa: E731

    story = []
    details = Table([
        [Paragraph(f"<b>{CUSTOMER}</b><br/>" + "<br/>".join(ADDRESS), label),
         Paragraph(f"<b>Account No :</b> {ACCOUNT}<br/><b>Account Type :</b> SAVINGS - REGULAR<br/>"
                   f"<b>Branch :</b> BANER, PUNE<br/><b>IFSC :</b> {IFSC}<br/><b>Currency :</b> INR", label)],
    ], colWidths=[95 * mm, 87 * mm])
    details.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("BOX", (0, 0), (-1, -1), 0.6, navy),
                                 ("LEFTPADDING", (0, 0), (-1, -1), 6), ("TOPPADDING", (0, 0), (-1, -1), 5),
                                 ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    story += [details, Spacer(1, 4 * mm),
              Paragraph(f"<b>Statement of account from {fmt(PERIOD[0])} to {fmt(PERIOD[1])}</b>"
                        f" &nbsp;·&nbsp; Opening balance INR {inr(OPENING_BALANCE)}", label),
              Spacer(1, 3 * mm)]

    data = [HEADERS]
    for r in rows:
        day = r["date"].strftime("%d/%m/%y")
        data.append([day, Paragraph(r["narration"], body), r["ref"], day,
                     inr(r["amount"]) if r["amount"] < 0 else "",
                     inr(r["amount"]) if r["amount"] > 0 else "",
                     inr(r["balance"])])
    widths = [14 * mm, 60 * mm, 26 * mm, 14 * mm, 24 * mm, 22 * mm, 22 * mm]
    table = Table(data, colWidths=widths, repeatRows=1)
    style = [
        ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 7.4),
        ("FONT", (0, 1), (-1, -1), "Helvetica", 7.4),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("BACKGROUND", (0, 0), (-1, 0), navy),
        ("ALIGN", (4, 0), (-1, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#b9c4d3")),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3),
    ]
    style += [("BACKGROUND", (0, i), (-1, i), light) for i in range(2, len(data), 2)]
    table.setStyle(TableStyle(style))
    story += [table, Spacer(1, 6 * mm)]

    summary = Table([
        ["STATEMENT SUMMARY", "", "", "", ""],
        ["Opening Balance", "Debits", "Credits", "Dr Count / Cr Count", "Closing Bal"],
        [inr(OPENING_BALANCE), inr(-sum(r["amount"] for r in debits)), inr(sum(r["amount"] for r in credits)),
         f"{len(debits)} / {len(credits)}", inr(closing)],
    ], colWidths=[36 * mm] * 5)
    summary.setStyle(TableStyle([
        ("SPAN", (0, 0), (-1, 0)), ("FONT", (0, 0), (-1, 1), "Helvetica-Bold", 7.6),
        ("FONT", (0, 2), (-1, 2), "Helvetica", 7.6), ("BOX", (0, 0), (-1, -1), 0.6, navy),
        ("BACKGROUND", (0, 0), (-1, 0), light), ("ALIGN", (0, 1), (-1, -1), "CENTER"),
    ]))
    story += [summary, Spacer(1, 4 * mm),
              Paragraph("This is a computer-generated <b>sample</b> statement for trying FinSight. "
                        f"{BANK}, the customer and the account are fictional; the data is made up.", small)]

    def page(canvas, doc):
        canvas.saveState()
        w, h = A4
        canvas.setFillColor(navy)
        canvas.rect(0, h - 22 * mm, w, 22 * mm, stroke=0, fill=1)
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica-Bold", 15)
        canvas.drawString(14 * mm, h - 13 * mm, BANK.upper())
        canvas.setFont("Helvetica", 8)
        canvas.drawString(14 * mm, h - 18 * mm, "Savings account statement  ·  SAMPLE DATA, NOT A REAL ACCOUNT")
        canvas.drawRightString(w - 14 * mm, h - 13 * mm, f"Page {doc.page}")
        canvas.setFillColor(grey)
        canvas.setFont("Helvetica", 7)
        canvas.drawString(14 * mm, 9 * mm, f"{BANK} · Demo document generated for FinSight · Account {ACCOUNT}")
        canvas.restoreState()

    doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=14 * mm, rightMargin=14 * mm, topMargin=28 * mm,
                            bottomMargin=16 * mm, title=f"{BANK} - sample statement",
                            author="FinSight", subject="Fictional demo bank statement")
    doc.build(story, onFirstPage=page, onLaterPages=page)


if __name__ == "__main__":
    transactions = build_transactions()
    write_csv(transactions)
    write_pdf(transactions)
    debit_total = -sum(t["amount"] for t in transactions if t["amount"] < 0)
    credit_total = sum(t["amount"] for t in transactions if t["amount"] > 0)
    print(f"{len(transactions)} transactions · debits {inr(debit_total)} · credits {inr(credit_total)}"
          f" · closing {inr(transactions[-1]['balance'])}")
    print(f"Wrote {os.path.relpath(PDF_PATH)} and {os.path.relpath(CSV_PATH)}")
