# app/validator/passport.py
import re
from datetime import datetime, timedelta

def validate_passport_expiry(text):
    date_pattern = r"(\d{2}[-/]\d{2}[-/]\d{4}|\d{4}[-/]\d{2}[-/]\d{2})"
    matches = re.findall(date_pattern, text)
    for date_str in matches:
        for fmt in ("%d-%m-%Y", "%d/%m/%Y", "%Y-%m-%d", "%Y/%m/%d"):
            try:
                expiry = datetime.strptime(date_str, fmt)
                if expiry > datetime.now() + timedelta(days=180):
                    return {"is_valid": True, "expiry_date": expiry.strftime("%Y-%m-%d"), "message": "Passport is valid for more than 6 months."}
                else:
                    return {"is_valid": False, "expiry_date": expiry.strftime("%Y-%m-%d"), "message": "Passport expiry is within 6 months."}
            except:
                continue
    return {"is_valid": False, "expiry_date": None, "message": "Could not detect expiry date."}
