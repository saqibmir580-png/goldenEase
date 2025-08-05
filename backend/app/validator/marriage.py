# app/validator/marriage.py
import re
from datetime import datetime

def validate_marriage_certificate(text):
    name_pattern = r"Name(?:\s*of\s*the)?\s*(?:Husband|Wife)?:?\s*([A-Za-z\s]+)"
    date_pattern = r"(\d{2}[-/]\d{2}[-/]\d{4})"

    names = re.findall(name_pattern, text)
    dates = re.findall(date_pattern, text)

    validated_date = None
    for date_str in dates:
        try:
            validated_date = datetime.strptime(date_str, "%d-%m-%Y").strftime("%Y-%m-%d")
            break
        except:
            continue

    return {
        "is_valid": bool(names) and bool(validated_date),
        "names_found": names,
        "marriage_date": validated_date,
        "message": "Marriage certificate validated." if names and validated_date else "Missing names or date in certificate."
    }
