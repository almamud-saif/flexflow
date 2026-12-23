@echo off
title FlexFlow Backend
cd /d "%~dp0backend"
if not exist .venv (
  python -m venv .venv
  call .venv\Scripts\activate
  pip install -r requirements.txt
) else (
  call .venv\Scripts\activate
)
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
pause
