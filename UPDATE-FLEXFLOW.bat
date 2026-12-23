@echo off
title FlexFlow Update
echo Applying update: installing packages and database changes...
cd /d "%~dp0backend"
if not exist .venv python -m venv .venv
call .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
cd /d "%~dp0frontend"
call npm install
echo.
echo Update finished. Now double-click START-FLEXFLOW.bat
pause
