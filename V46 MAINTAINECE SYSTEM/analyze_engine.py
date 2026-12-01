import sqlite3
import pandas as pd

def run_diagnostics():
    conn = sqlite3.connect("v46_engine.db")

    # Load SQL tables into Pandas DataFrames
    df_logs = pd.read_sql_query("SELECT * FROM engine_telemetry", conn)
    df_rules = pd.read_sql_query("SELECT * FROM fault_knowledge_base", conn)

    print("\n================ V-46 TELEMETRY DATA ================")
    print(df_logs.to_string(index=False))

    diagnostic_results = []

    # Evaluate every engine log against SQL diagnostic rules
    for _, engine in df_logs.iterrows():
        faults_found = []

        # 1. Rule-Based Fault Detection
        for _, rule in df_rules.iterrows():
            param = rule["parameter"]
            val = engine[param]
            thresh = rule["threshold"]
            op = rule["operator"]

            is_fault = (op == "<" and val < thresh) or (op == ">" and val > thresh)

            if is_fault:
                faults_found.append({
                    "Engine Serial": engine["engine_serial"],
                    "Operating Hours": engine["operating_hours"],
                    "Subsystem": rule["subsystem"],
                    "Detected Fault": rule["fault_name"],
                    "Severity": rule["severity"],
                    "Reading vs Threshold": f"{val} ({op} {thresh})",
                    "Recommended Solution": rule["recommended_solution"]
                })

        # 2. Predictive Maintenance Check (Overhaul & Wear Life)
        hours = engine["operating_hours"]
        if hours >= 600:
            faults_found.append({
                "Engine Serial": engine["engine_serial"],
                "Operating Hours": hours,
                "Subsystem": "General Overhaul",
                "Detected Fault": "Approaching / Exceeded TBO (Time Between Overhauls)",
                "Severity": "PREDICTIVE",
                "Reading vs Threshold": f"{hours} hrs (>= 600 hrs)",
                "Recommended Solution": "Schedule depot-level overhaul: inspect cylinder liners, piston rings, crankshaft bearings, and supercharger drive."
            })
        elif hours >= 500:
            faults_found.append({
                "Engine Serial": engine["engine_serial"],
                "Operating Hours": hours,
                "Subsystem": "Preventive Service",
                "Detected Fault": "High-Hour Wear Warning",
                "Severity": "PREDICTIVE",
                "Reading vs Threshold": f"{hours} hrs (>= 500 hrs)",
                "Recommended Solution": "Perform oil spectrographic analysis, check valve clearances, and clean air cleaner cyclone tubes."
            })

        # If no faults or warnings, mark engine as combat-ready
        if not faults_found:
            diagnostic_results.append({
                "Engine Serial": engine["engine_serial"],
                "Operating Hours": hours,
                "Subsystem": "All Systems",
                "Detected Fault": "NONE (Nominal)",
                "Severity": "HEALTHY",
                "Reading vs Threshold": "Within Limits",
                "Recommended Solution": "Engine serviceable. Continue routine 50-hour maintenance checks."
            })
        else:
            diagnostic_results.extend(faults_found)

    df_report = pd.DataFrame(diagnostic_results)

    print("\n================ DIAGNOSTIC & PREDICTIVE REPORT ================")
    for _, row in df_report.iterrows():
        print(f"\n[{row['Severity']}] Engine: {row['Engine Serial']} ({row['Operating Hours']} hrs)")
        print(f"  Subsystem : {row['Subsystem']}")
        print(f"  Issue     : {row['Detected Fault']} | {row['Reading vs Threshold']}")
        print(f"  Solution  : {row['Recommended Solution']}")

    # Save report to CSV and back to SQLite for record keeping
    df_report.to_csv("v46_maintenance_report.csv", index=False)
    df_report.to_sql("maintenance_reports", conn, if_exists="replace", index=False)
    conn.close()
    print("\n[SUCCESS] Report saved to 'v46_maintenance_report.csv' and SQL table 'maintenance_reports'.")

if __name__ == "__main__":
    run_diagnostics()