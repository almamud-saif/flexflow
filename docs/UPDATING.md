# Updating FlexFlow (no full setup again)

You never need to delete the folder or redo the full setup for an update.

## How updates arrive
- Each update is a small zip containing ONLY the changed files, keeping the
  same folder structure (for example `frontend/src/App.jsx`).
- Your account data lives in `backend/db.sqlite3`. Updates never include or
  overwrite that file, so your accounts and jobs stay safe.

## Applying an update (2 minutes)
1. Stop both server windows with Ctrl+C.
2. Extract the update zip INTO your existing `flexflow` folder.
   Windows will ask about replacing files: choose "Replace the files".
3. Double-click `UPDATE-FLEXFLOW.bat` once (installs any new packages and
   applies database changes; safe to run every time).
4. Double-click `START-FLEXFLOW.bat` and open http://localhost:5173.

## Daily start
Double-click `START-FLEXFLOW.bat`. It opens the backend and frontend
windows for you. No commands to type.

## First time on a new computer
Extract the full project zip, double-click `UPDATE-FLEXFLOW.bat`, then in
the backend folder run `python manage.py seed_demo` once for demo data,
then `START-FLEXFLOW.bat`.
