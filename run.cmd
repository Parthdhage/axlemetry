@echo off
setlocal
cd /d "%~dp0"
set PYTHONNOUSERSITE=1
set "AX_PY=.venv\Scripts\python.exe"
if exist ".venv\python.exe" set "AX_PY=.venv\python.exe"
if not exist "%AX_PY%" (
  echo Create the environment using the instructions in README.md.
  exit /b 1
)
"%AX_PY%" -s -m streamlit run app.py --server.address 127.0.0.1 --browser.gatherUsageStats false
