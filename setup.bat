@echo off
echo ===================================================
echo    Prosperity Quant Terminal - System Setup
echo ===================================================

:: 1. Create Virtual Environment
IF NOT EXIST venv (
    echo [+] Creating fresh Virtual Environment...
    python -m venv venv
) ELSE (
    echo [+] Virtual Environment already exists.
)

:: 2. Activate and Install
echo [+] Activating environment and installing dependencies...
call venv\Scripts\activate
python -m pip install --upgrade pip --quiet
pip install -r requirements.txt

:: 3. Scaffold Directory Structure
echo [+] Verifying folder structure...
if not exist "data" mkdir data
if not exist "bot" mkdir bot
if not exist "backtests" mkdir backtests

echo ===================================================
echo [+] SETUP COMPLETE. 
echo [+] You can now run the terminal using 'start.bat'.
pause