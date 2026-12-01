import sqlite3
import pandas as pd

def init_database():
    conn = sqlite3.connect("v46_engine.db")
    cursor = conn.cursor()

    # 1. Table for Fault Rules & Maintenance Solutions
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS fault_knowledge_base (
        fault_id INTEGER PRIMARY KEY AUTOINCREMENT,
        subsystem TEXT,
        fault_name TEXT,
        parameter TEXT,
        operator TEXT,
        threshold REAL,
        severity TEXT,
        recommended_solution TEXT
    )
    """)

    # 2. Table for Incoming Engine Telemetry Logs
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS engine_telemetry (
        log_id INTEGER PRIMARY KEY AUTOINCREMENT,
        engine_serial TEXT,
        operating_hours REAL,
        rpm INTEGER,
        oil_pressure_kgf REAL,
        coolant_temp_c REAL,
        exhaust_temp_c REAL,
        boost_pressure_bar REAL,
        air_start_pressure_kgf REAL
    )
    """)

    # Clear existing rules to prevent duplicates on re-run
    cursor.execute("DELETE FROM fault_knowledge_base")

    # Insert V-46 Diagnostic Rules
    rules = [
        ("Lubrication", "Low Oil Pressure", "oil_pressure_kgf", "<", 2.2, "CRITICAL",
         "Stop engine immediately. Clean centrifugal oil filter, inspect oil pump relief valve, and check bearing clearances."),
        ("Cooling", "Engine Overheating", "coolant_temp_c", ">", 112.0, "CRITICAL",
         "Reduce load/idle engine. Clean dust/debris from radiator fins, check coolant level, and inspect water pump & thermostat."),
        ("Fuel System", "Injector / Fuel Pump Fault", "exhaust_temp_c", ">", 620.0, "WARNING",
         "Check for black smoke. Bleed air from fuel system, inspect fuel filters, and test/calibrate NK-12 injection pump & nozzles."),
        ("Supercharger", "Low Boost / Impeller Wear", "boost_pressure_bar", "<", 0.55, "WARNING",
         "Inspect centrifugal supercharger impeller for dust erosion, check intake seals, and verify drive gear coupling."),
        ("Air Start System", "Low Pneumatic Start Pressure", "air_start_pressure_kgf", "<", 85.0, "ADVISORY",
         "Recharge onboard compressed air cylinders via AK-150 compressor and check air distributor valves for leaks.")
    ]

    cursor.executemany("""
    INSERT INTO fault_knowledge_base (subsystem, fault_name, parameter, operator, threshold, severity, recommended_solution)
    VALUES (?, ?, ?, ?, ?, ?, ?)
    """, rules)

    # Clear and insert sample telemetry data (mix of healthy and faulty engines)
    cursor.execute("DELETE FROM engine_telemetry")
    sample_logs = [
        ("V46-IND-001", 320.5, 1800, 3.8, 88.0, 490.0, 0.72, 120.0),  # Healthy
        ("V46-IND-002", 540.0, 1900, 1.7, 96.0, 510.0, 0.68, 115.0),  # Low Oil Pressure
        ("V46-IND-003", 610.2, 2000, 3.2, 118.5, 645.0, 0.48, 80.0),  # Overheating + High EGT + Low Boost + Low Air
        ("V46-IND-004", 150.0, 1600, 4.1, 82.0, 450.0, 0.75, 130.0)   # Healthy
    ]

    cursor.executemany("""
    INSERT INTO engine_telemetry (engine_serial, operating_hours, rpm, oil_pressure_kgf, coolant_temp_c, exhaust_temp_c, boost_pressure_bar, air_start_pressure_kgf)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, sample_logs)

    conn.commit()
    conn.close()
    print("[SUCCESS] Database 'v46_engine.db' initialized with V-46 rules and telemetry logs.")

if __name__ == "__main__":
    init_database()