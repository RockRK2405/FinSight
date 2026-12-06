import pytest

from finsight.categorizer import categorize, extract_merchant


@pytest.mark.parametrize("description, amount, category", [
    ("Starbucks Coffee", -5.5, "Food & Dining"),
    ("UPI/DR/402315678901/ZOMATO/YESB/zomato@ybl", -450, "Food & Dining"),
    ("Grocery Store", -75, "Groceries"),
    ("Amazon Online Shopping", -20, "Shopping"),
    ("UPI/DR/1234/FLIPKART INTERNET/YESB/fk@apl", -999, "Shopping"),  # brand beats generic "internet"
    ("Amazon Prime Membership", -1499, "Entertainment"),
    ("YouTube Premium", -129, "Entertainment"),  # not Insurance despite "premium"
    ("Uber Ride", -15, "Transport"),
    ("UBER EATS ORDER", -300, "Food & Dining"),
    ("Electricity Bill Payment", -120, "Bills & Utilities"),
    ("Gym Membership", -50, "Health & Fitness"),
    ("Credit Card Payment", -500, "Credit Card Payment"),
    ("CC 000512967XXXXXX7316 AUTOPAY SI-TAD", -9870, "Credit Card Payment"),  # autopay, total amount due
    ("CC 000416021XXXXXX4821 AUTOPAY SI-MAD", -2000, "Credit Card Payment"),  # minimum amount due
    ("ATM Withdrawal", -200, "Cash Withdrawal"),
    ("Netflix Subscription", -10.99, "Entertainment"),
    # A shop paid over UPI is not a person-to-person transfer
    ("UPI-TANISHQ JEWELLERS-TANISHQ@HDFCBANK-YESB0YBLUPI-626512345678-DIWALI GIFT", -18500, "Shopping"),
    ("UPI-SHREE JEWELLERS-SHREEJ@OKAXIS-YESB0YBLUPI-626512345678-PAYMENT", -6000, "Shopping"),
    ("UPI-CHITALE BANDHU-CHITALE@SBI-YESB0YBLUPI-626512345678-SWEETS", -1640, "Food & Dining"),
    ("UPI-GANESH SWEETS-GANESH@OKICICI-YESB0YBLUPI-626512345678-PAYMENT", -320, "Food & Dining"),
    ("ACH D- BAJAJ FINANCE LTD-EMI", -4500, "Loans & EMI"),
    ("ACH D- GROWW MUTUAL FUND SIP", -10000, "Investments"),
    ("SMS CHARGES QTR", -17.7, "Fees & Charges"),
    ("INDIGO 6E 2134 BLR-GOI", -6840, "Travel"),
    ("UPI/DR/1234/RAHUL SHARMA/HDFC/rahul@okhdfcbank", -2000, "Transfers"),
    ("Something unknown", -10, "Other"),
    ("Salary Credit", 3000, "Salary"),
    ("NEFT CR-ACME CORP-SALARY OCT", 85000, "Salary"),
    ("SB INTEREST CREDIT", 120, "Interest & Dividends"),
    ("Amazon", 499, "Refunds & Cashback"),
    ("IMPS-123456-JOHN DOE-ICIC0001234", 5000, "Transfers In"),
    ("Mystery credit", 10, "Other Income"),
])
def test_categorize(description, amount, category):
    assert categorize(description, amount)[0] == category


def test_word_boundaries_avoid_false_matches():
    # "bus" must not match "business", "tax" must not match "taxi"
    assert categorize("Business lunch", -100)[0] != "Transport"
    assert categorize("City taxi", -100)[0] == "Transport"


@pytest.mark.parametrize("description, amount, merchant", [
    ("UPI/DR/402315678901/ZOMATO/YESB/zomato@ybl", -450, "Zomato"),
    ("UPI/DR/402315678901/RAHUL SHARMA/HDFC/rahul@okhdfcbank", -2000, "Rahul Sharma"),
    ("POS 416021XXXXXX4821 MCDONALDS", -300, "McDonald's"),
    ("BBPS/BESCOM ELECTRICITY/1234567", -1800, "BESCOM"),
    ("IB BILLPAY DR-CREDIT CARD BILL-XX4821", -9000, "Credit Card Bill"),
    ("CC 000512967XXXXXX7316 AUTOPAY SI-TAD", -9870, "Credit Card Bill"),
    ("UPI-SWIGGY-SWIGGY8@YBL-YESB0YBLUPI-626512345678-PAYMENT FROM PHONE", -420, "Swiggy"),
    ("ATM WDL-ATM CASH 123456 MG ROAD", -2000, "ATM / Cash"),
    ("NEFT CR-ACME TECHNOLOGIES PVT LTD-SALARY", 85000, "Acme Technologies"),
])
def test_extract_merchant(description, amount, merchant):
    category, kw = categorize(description, amount)
    assert extract_merchant(description, kw, category) == merchant
