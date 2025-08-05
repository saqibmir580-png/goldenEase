import re
from datetime import datetime

def validate_property_document(text: str):
    result = {
        "is_valid": False,
        "owner_name": None,
        "property_id": None,
        "property_address": None,
        "issue_date": None,
        "message": "Could not extract required property details."
    }

    # Extract Name
    name_match = re.search(r"(Name|Owner)\s*[:\-]\s*(.+)", text, re.IGNORECASE)
    if name_match:
        result["owner_name"] = name_match.group(2).strip()

    # Extract Property ID
    reg_match = re.search(r"(Registration\s*Number|Reg\s*No)\s*[:\-]\s*([\w\-]+)", text, re.IGNORECASE)
    if reg_match:
        result["property_id"] = reg_match.group(2).strip()

    # Extract Address
    address_match = re.search(r"(Property\s*Address|Address)\s*[:\-]\s*(.+)", text, re.IGNORECASE)
    if address_match:
        result["property_address"] = address_match.group(2).strip()

    # Extract Issue Date
    date_match = re.search(r"Issue\s*Date\s*[:\-]\s*(\d{2}[/-]\d{2}[/-]\d{4})", text)
    if date_match:
        try:
            parsed_date = datetime.strptime(date_match.group(1), "%d-%m-%Y")
            result["issue_date"] = parsed_date.strftime("%Y-%m-%d")
        except:
            pass

    # Final Validation
    if result["owner_name"] and result["property_id"] and result["property_address"]:
        result["is_valid"] = True
        result["message"] = "Property document is valid."
    else:
        result["message"] = "Missing required fields."

    return result
