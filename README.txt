LockedIn Web App
================

This project is now set up to run locally and deploy as a live Flask website.

Features
--------
- User registration/login
- Food and macro logging
- Workout logging
- Weight tracking
- Public activity feed

Local Run
---------
1. Open a terminal in this folder.
2. Create and activate a virtual environment.
   Windows PowerShell:
   python -m venv .venv
   .venv\Scripts\Activate.ps1

   macOS/Linux:
   python3 -m venv .venv
   source .venv/bin/activate
3. Install dependencies:
   pip install -r requirements.txt
4. Set a local secret key (recommended):
   Windows PowerShell:
   $env:SECRET_KEY="replace-with-a-long-random-string"

   macOS/Linux:
   export SECRET_KEY="replace-with-a-long-random-string"
5. Run:
   python app.py
6. Open http://127.0.0.1:5000

Production Environment Variables
--------------------------------
- SECRET_KEY: required for production sessions/security.
- PORT: provided automatically by most hosts.
- DATABASE_PATH: optional path to SQLite file. If omitted, defaults to lockedin.db.
- FLASK_DEBUG: set to 0 in production.

Deploy on Render (recommended quick path)
------------------------------------------
1. Push this project to a GitHub repo.
2. In Render, create a new Web Service from that repo.
3. Use these settings:
   - Runtime: Python
   - Build command: pip install -r requirements.txt
   - Start command: gunicorn app:app
4. Add environment variable:
   - SECRET_KEY = a long random value
5. Optional but recommended for data persistence:
   - Add a Render Disk (persistent storage).
   - Mount path example: /var/data
   - Set DATABASE_PATH=/var/data/lockedin.db
6. Deploy. Render gives you a public URL.

Important Production Note
-------------------------
SQLite is fine for small traffic, but it is not ideal for larger multi-user production workloads. For long-term public usage, move to PostgreSQL.
