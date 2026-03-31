#!/bin/bash
echo "==================================================="
echo "   Prosperity Quant Terminal - Mac/Linux Setup"
echo "==================================================="

# 1. Create Virtual Environment
if [ ! -d "venv" ]; then
    echo "[+] Creating fresh Virtual Environment..."
    python3 -m venv venv
else
    echo "[+] Virtual Environment already exists."
fi

# 2. Activate and Install
echo "[+] Activating environment and installing dependencies..."
source venv/bin/activate
pip install --upgrade pip --quiet
pip install -r requirements.txt

# 3. Scaffold Directory Structure
echo "[+] Verifying folder structure..."
mkdir -p data bot backtests

echo "==================================================="
echo "[+] SETUP COMPLETE. "
echo "[+] You can now run the terminal using ./start.sh"