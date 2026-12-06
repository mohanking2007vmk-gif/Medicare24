MEDICARE EHR PROJECT - WINDOWS SETUP

1. Extract EHR_Project.zip.
2. Open the extracted EHR_Project folder in File Explorer.
3. Click the folder address bar, type powershell, and press Enter.
4. Run these commands:

   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   py -m pip install -r requirements.txt
   py -m uvicorn main:app --reload

5. Open http://127.0.0.1:8000
6. API documentation: http://127.0.0.1:8000/docs

This project uses FastAPI and SQLite. The database file ehr.db is created automatically.
The app.py Flask experiment is not used; start only main.py with Uvicorn.

IMPORTANT: This is an educational prototype. It has no authentication, authorization,
encryption, audit trail, backup system, or compliance review. Do not enter real patient
information. Use fictional/sample data only until appropriate safeguards are added.
