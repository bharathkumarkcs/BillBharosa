@echo off
rem BillBharosa: one-click start on Windows.
rem First run: makes a Python environment, installs the packages and creates .env (a few minutes).
rem Every run: starts the app and opens http://127.0.0.1:8080 in your browser.
cd /d "%~dp0"

rem Use the first Python that really runs (the "py" launcher or "python").
set "PY="
python -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>nul && set "PY=python"
if not defined PY py -3 -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>nul && set "PY=py -3"
if not defined PY (
  echo Python 3.11 or newer is needed. Install it from https://www.python.org/downloads/
  echo and tick "Add python.exe to PATH" during the install. Then run start.bat again.
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo Making the Python environment in .venv ...
  %PY% -m venv .venv || goto :failed
)
if not exist ".venv\installed.txt" (
  echo Installing the packages. This happens only once ...
  ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.lock || goto :failed
  echo done> ".venv\installed.txt"
)
if not exist ".env" copy ".env.example" ".env" >nul

echo.
echo BillBharosa is starting. Your browser opens by itself.
echo Click "Try BillBharosa" to load the five sample bills. Close this window to stop.
echo.
".venv\Scripts\python.exe" run.py --open
goto :eof

:failed
echo Something went wrong while setting up. Check your internet connection and run start.bat again.
pause
exit /b 1
