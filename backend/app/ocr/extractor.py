# app/ocr.py
from PIL import Image
import pytesseract
import io
import pdfplumber
import fitz  # PyMuPDF

def extract_text_from_file(filename, content):
    file_ext = filename.lower().split('.')[-1]

    if file_ext == "pdf":
        try:
            # Step 1: Try pdfplumber (for actual text layer)
            with pdfplumber.open(io.BytesIO(content)) as pdf:
                text = "\n".join([page.extract_text() or "" for page in pdf.pages])
                if text.strip():
                    return text

            # Step 2: Fallback - use OCR on images from PDF pages
            doc = fitz.open(stream=content, filetype="pdf")
            text = ""
            for page in doc:
                pix = page.get_pixmap(dpi=300)
                img = Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")
                text += pytesseract.image_to_string(img)

            return text

        except Exception as e:
            return f"OCR failed: {str(e)}"

    elif file_ext in ["jpg", "jpeg", "png"]:
        try:
            image = Image.open(io.BytesIO(content)).convert("RGB")
            return pytesseract.image_to_string(image)
        except Exception as e:
            return f"OCR failed for image: {str(e)}"

    else:
        raise ValueError("Unsupported file type: only PDF, JPG, JPEG, PNG allowed.")
