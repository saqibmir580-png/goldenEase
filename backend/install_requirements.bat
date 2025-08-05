@echo off
echo Installing Python dependencies...
cd /d "c:\Users\AiT\OneDrive\Desktop\document_validator\backend"

REM Activate virtual environment if it exists
if exist "venv\Scripts\activate.bat" (
    echo Activating virtual environment...
    call venv\Scripts\activate.bat
) else (
    echo No virtual environment found, using system Python...
)

REM Install requirements
echo Installing requirements from requirements.txt...
pip install -r requirements.txt

echo.
echo Installation complete!
echo.
echo Note: For pytesseract to work properly, you also need to install Tesseract OCR:
echo 1. Download from: https://github.com/UB-Mannheim/tesseract/wiki
echo 2. Install and add to PATH, or set TESSDATA_PREFIX environment variable
echo.
pause
