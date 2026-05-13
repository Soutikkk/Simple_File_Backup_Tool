@echo off
echo ===================================
echo Auto File Backup Tool
echo ===================================
echo.
echo Installing dependencies if missing...
pip install -r requirements.txt >nul 2>&1
echo Starting application...
echo You can access the tool at http://127.0.0.1:5000
echo Do not close this window while using the application.
echo.
python app.py
pause
