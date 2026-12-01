V46 Engine Component Register

Run without creating an EXE:
1. Install Python 3.10+ (your current Python can be used if dependencies work).
2. Open this folder in File Explorer, type cmd in the address bar, press Enter.
3. Run: py -m pip install -r requirements.txt
4. Double-click run_app.bat, or run: py v46_component_serial_generator.py

Features: engine number field, automatic V46 serial, SQLite persistence, search/edit/delete, crankcase pair shares serial and engine number, PDF/Excel/Word/PNG export. Existing database is migrated automatically to add the engine_number field.

Note: V46-#### is an app-generated tracking serial, not a verified official AVNL/HVF identifier.
