@echo off
echo [+] Booting Prosperity Quant Terminal...

:: Activate the virtual environment
call venv\Scripts\activate

:: Launch the Streamlit application
streamlit run app.py

pause