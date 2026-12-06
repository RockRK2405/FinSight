"""Deterministic three-month demo statement (Indian bank style narrations).

Powers the "Try the demo" button and doubles as a realistic test fixture.
The issuing bank is fictional.
"""

from __future__ import annotations

import csv
import datetime as dt
import io
import random

from .parsers.normalize import RawTransaction

START = dt.date(2026, 8, 1)
MONTHS = (8, 9, 10)
OPENING_BALANCE = 124_350.00


def _ref(rng: random.Random) -> str:
    return str(rng.randint(10**11, 10**12 - 1))


def _events(rng: random.Random) -> list[tuple[dt.date, str, float]]:
    ev: list[tuple[dt.date, str, float]] = []

    def add(day: dt.date, narration: str, amount: float) -> None:
        ev.append((day, narration, round(amount, 2)))

    for month in MONTHS:
        d = lambda day: dt.date(2026, month, day)  # noqa: E731
        mon = d(1).strftime("%b").upper()
        add(d(1), f"NEFT CR-ACME TECHNOLOGIES PVT LTD-SALARY {mon} 2026", 85_000)
        add(d(3), f"UPI/DR/{_ref(rng)}/RAMESH KUMAR/SBIN/rameshk@oksbi/House rent {mon}", -22_000)
        add(d(5), "ACH D- GROWW MUTUAL FUND SIP-AXIS BLUECHIP", -10_000)
        add(d(7), "POS 416021XXXXXX4821 NETFLIX.COM", -649)
        add(d(10), f"BBPS/AIRTEL POSTPAID/{_ref(rng)}", -799)
        add(d(12), f"BBPS/BESCOM ELECTRICITY/{_ref(rng)}", -rng.choice([1_642.0, 1_875.0, 2_104.0]))
        add(d(15), f"UPI/DR/{_ref(rng)}/CULTFIT/YESB/cultfit@ybl/Membership", -1_499)
        add(d(18), "POS 416021XXXXXX4821 SPOTIFY INDIA", -119)
        add(d(20), "IB BILLPAY DR-CREDIT CARD BILL-XX4821", -rng.choice([8_450.0, 11_230.0, 14_675.0]))
        add(d(rng.randint(6, 26)), f"ATM WDL-ATM CASH {_ref(rng)[:6]} MG ROAD BANGALORE", -rng.choice([2_000, 3_000, 5_000]))

        for _ in range(rng.randint(8, 11)):
            vendor, vpa = rng.choice([("ZOMATO", "zomato@ybl"), ("SWIGGY", "swiggy@icici"), ("STARBUCKS COFFEE", "starbucks@hdfcbank")])
            add(d(rng.randint(1, 28)), f"UPI/DR/{_ref(rng)}/{vendor}/YESB/{vpa}", -rng.randrange(180, 950, 10))
        for _ in range(rng.randint(4, 6)):
            vendor = rng.choice(["BIGBASKET", "BLINKIT", "ZEPTO"])
            add(d(rng.randint(1, 28)), f"UPI/DR/{_ref(rng)}/{vendor}/ICIC/{vendor.lower()}@icici", -rng.randrange(380, 2600, 10))
        for _ in range(rng.randint(6, 9)):
            vendor = rng.choice(["UBER INDIA", "OLA CABS", "RAPIDO"])
            add(d(rng.randint(1, 28)), f"UPI/DR/{_ref(rng)}/{vendor}/AXIS/{vendor.split()[0].lower()}@axisbank", -rng.randrange(95, 480, 5))
        add(d(rng.randint(2, 27)), "POS 416021XXXXXX4821 HPCL FUEL STATION", -rng.choice([1_500.0, 2_000.0, 2_200.0]))
        for _ in range(rng.randint(2, 3)):
            vendor = rng.choice(["AMAZON PAY INDIA", "FLIPKART INTERNET", "MYNTRA DESIGNS"])
            add(d(rng.randint(1, 28)), f"UPI/DR/{_ref(rng)}/{vendor}/YESB/{vendor.split()[0].lower()}@apl", -rng.choice([499.0, 899.0, 1_299.0, 2_499.0, 3_999.0]))
        add(d(rng.randint(1, 28)), f"UPI/DR/{_ref(rng)}/PRIYA NAIR/HDFC/priya.n@okhdfcbank/Dinner split", -rng.randrange(400, 1800, 50))

    sep = lambda day: dt.date(2026, 9, day)  # noqa: E731
    oct_ = lambda day: dt.date(2026, 10, day)  # noqa: E731
    add(sep(9), f"UPI/CR/{_ref(rng)}/AMAZON PAY INDIA/YESB/amazon@apl/Refund", 1_299)
    add(sep(24), "HDFC LIFE INSURANCE PREMIUM-POLICY 4410XXXX", -12_500)
    add(sep(30), "SB INTEREST CREDIT", 1_245.60)
    add(sep(30), "SMS CHARGES FOR QTR JUL-SEP 26 INCL GST", -17.70)
    add(sep(14), f"UPI/CR/{_ref(rng)}/PRIYA NAIR/HDFC/priya.n@okhdfcbank/Concert tickets", 1_500)
    add(oct_(11), f"UPI/DR/{_ref(rng)}/PHARMEASY/YESB/pharmeasy@ybl", -846)
    add(oct_(17), "INDIGO AIRLINES BLR-GOI 6E2134", -6_840)
    add(oct_(17), "MAKEMYTRIP INDIA PVT LTD HOTEL GOA", -5_420)
    add(oct_(22), "POS 416021XXXXXX4821 BOOKMYSHOW", -980)
    add(oct_(28), "NEFT CR-ACME TECHNOLOGIES PVT LTD-DIWALI BONUS", 15_000)
    return ev


def sample_transactions() -> list[RawTransaction]:
    rng = random.Random(2026)
    events = sorted(_events(rng), key=lambda e: e[0])
    balance = OPENING_BALANCE
    out = []
    for day, narration, amount in events:
        balance = round(balance + amount, 2)
        out.append(RawTransaction(day, narration, amount, balance))
    return out


def sample_csv() -> str:
    """The demo statement as a bank-style CSV export (newest last, preamble rows included)."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["FinSight Demo Bank - Savings Account Statement"])
    writer.writerow(["Account No: XXXXXXXX4821", "", "Period: 01/08/2026 to 31/10/2026"])
    writer.writerow([])
    writer.writerow(["Date", "Narration", "Chq./Ref.No.", "Value Dt", "Withdrawal Amt.", "Deposit Amt.", "Closing Balance"])
    for i, t in enumerate(sample_transactions()):
        date = t.date.strftime("%d/%m/%y")
        writer.writerow([
            date, t.description, f"{i + 1:012d}",
            date, f"{-t.amount:,.2f}" if t.amount < 0 else "", f"{t.amount:,.2f}" if t.amount > 0 else "",
            f"{t.balance:,.2f}",
        ])
    return buf.getvalue()
