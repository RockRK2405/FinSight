import pandas as pd
from typing import List, Dict
import re
from doctr.io import DocumentFile
from doctr.models import ocr_predictor

def extract_transactions_from_csv(file_path: str) -> List[Dict]:
    try:
        df = pd.read_csv(file_path)

        # Preview of standardizing column names
        df.columns = [col.strip().lower().replace(" ", "_") for col in df.columns]

        # Optional: Display top 5 rows for now
        transactions = df.to_dict(orient="records")  # limit for preview
        return transactions
    except Exception as e:
        raise RuntimeError(f"Failed to read CSV: {str(e)}")

def clean_extracted_text(raw_text: str) -> List[str]:
    """
    Cleans raw OCR extracted text.
    Removes headers/footers and keeps only useful transaction lines.
    """
    lines = raw_text.splitlines()
    clean_lines = []
    for line in lines:
        line = ' '.join(line.split())  # Normalize multiple spaces to a single space
        if not line:
            continue
        # Skip unnecessary sections like account holder, statement period, etc.
        if any(skip_word in line.lower() for skip_word in ["account holder", "account number", "statement period", "closing balance"]):
            continue
        if all(word in line.lower() for word in ["date", "description", "withdrawal", "deposit", "balance"]):
            continue
        clean_lines.append(line)
    return clean_lines


def parse_transaction_data(text: str) -> List[Dict]:
    """
    Parses extracted text from bank statement PDF into structured transactions.
    """
    lines = clean_extracted_text(text)  # Get clean lines
    transactions = []
    i = 0

    while i < len(lines):
        line = lines[i]
        
        # Match date pattern (dd-MMM-yy or dd-MMM-yyyy)
        date_match = re.match(r'(\d{2}-[a-zA-Z]{3}-\d{2,4})\s+(.*)', line)
        if not date_match:
            i += 1
            continue
            
        date = date_match.group(1)
        description = date_match.group(2)
        
        # Look ahead for amount and balance
        if i + 2 >= len(lines):
            break
            
        amount_str = lines[i+1]
        balance_str = lines[i+2]
        
        try:
            # Determine if amount is income or expense based on description
            amount = float(amount_str)
            is_income = any(keyword in description.lower() 
                           for keyword in ["salary", "credit", "deposit", "refund"])
            
            transactions.append({
                "date": date,
                "description": description,
                "amount": abs(amount) if is_income else -abs(amount),
                "balance": float(balance_str)
            })
            
            i += 3
        except ValueError:
            i += 1

    if not transactions:
        raise ValueError("Could not parse any valid transactions.")
        
    return transactions



def extract_text_from_pdf(file_path: str) -> str:
    try:
        # Load the document using DocTR
        doc = DocumentFile.from_pdf(file_path)

        # Get OCR predictions
        model = ocr_predictor(det_arch='db_mobilenet_v3_large', reco_arch='crnn_mobilenet_v3_small', pretrained=True)
        predictions = model(doc)

        extracted_text = ""

        for page_idx, page in enumerate(predictions.pages):
            extracted_text += f"\n\n--- Page {page_idx + 1} ---\n"
            
            for block in page.blocks:
                for line in block.lines:
                    line_text = ""
                    for word in line.words:
                        line_text += word.value + " "
                    extracted_text += line_text.strip() + "\n"  # ADD NEWLINE after line

        # 🌟 DEBUG PRINT
        print("\n===== OCR EXTRACTED TEXT START =====\n")
        print(extracted_text)
        print("\n===== OCR EXTRACTED TEXT END =====\n")

        # Now parse
        transactions = parse_transaction_data(extracted_text)
        return transactions

    except Exception as e:
        raise RuntimeError(f"Failed to extract and parse PDF using DocTR: {str(e)}")


