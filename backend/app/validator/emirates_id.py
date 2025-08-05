# app/validator/emirates_id.py
import re
from datetime import datetime

def validate_emirates_id(text: str):
    # Emirates ID format: 784-YYYY-XXXXXXX-X
    id_pattern = r"\b784-\d{4}-\d{7}-\d{1}\b"
    emirates_id_match = re.search(id_pattern, text)
    emirates_id = emirates_id_match.group() if emirates_id_match else None

    # Date pattern: supports both dd-mm-yyyy and dd/mm/yyyy
    date_pattern = r"(\d{2}[/-]\d{2}[/-]\d{4})"
    dates = re.findall(date_pattern, text)

    for date_str in dates:
        for fmt in ("%d-%m-%Y", "%d/%m/%Y"):
            try:
                expiry = datetime.strptime(date_str, fmt)
                if expiry.date() >= datetime.now().date():
                    return {
                        "is_valid": True,
                        "emirates_id": emirates_id,
                        "expiry_date": expiry.strftime("%Y-%m-%d"),
                        "message": "Emirates ID is valid and not expired."
                    }
                else:
                    return {
                        "is_valid": False,
                        "emirates_id": emirates_id,
                        "expiry_date": expiry.strftime("%Y-%m-%d"),
                        "message": "Emirates ID is expired."
                    }
            except ValueError:
                continue

    return {
        "is_valid": False,
        "emirates_id": emirates_id,
        "expiry_date": None,
        "message": "Could not find valid expiry date in Emirates ID."
    }
