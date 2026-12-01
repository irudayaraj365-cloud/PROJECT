# V46 Engine Stripping Verification

An offline Windows desktop application to compare registered engine numbers and embodiment values with values recorded during engine stripping.

## Features
- Compare expected and stripped engine numbers
- Compare expected and stripped embodiment values
- Show MATCH / MISMATCH results
- Save and manage verification records in a local SQLite database
- Search records and export to CSV for Excel
- Runs locally; no internet connection required

## Requirements
- Python 3
- Tkinter and SQLite (usually included with standard Windows Python installations)

## Run on Windows
Open Command Prompt in this folder and run:

```cmd
py v46_stripping_verification.py
```

The app creates its local database in `v46_stripping_data` automatically.

## Important
Verify results against official records and physical markings. Do not commit confidential factory records, real engine identifiers, or the local database to a public repository.
