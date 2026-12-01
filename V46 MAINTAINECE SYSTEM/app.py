import os
import sqlite3
import pandas as pd
import streamlit as st
from setup_db import init_database

# Page Configuration
st.set_page_config(page_title="V-46 Engine Diagnostic System", layout="wide")

# Auto-initialize SQLite DB on first launch
if not os.path.exists("v46_engine.db"):
    init_database()

def get_connection():
    return sqlite3.connect("v46_engine.db")

def evaluate_engine(serial, hours, rpm, oil_p, coolant_t, exhaust_t, boost_p, air_p):
    conn = get_connection()
    df_rules = pd.read_sql_query("SELECT * FROM fault_knowledge_base", conn)
    conn.close()

    readings = {
        "oil_pressure_kgf": oil_p,
        "coolant_temp_c": coolant_t,
        "exhaust_temp_c": exhaust_t,
        "boost_pressure_bar": boost_p,
        "air_start_pressure_kgf": air_p
    }

    alerts = []

    # 1. Check Sensor Threshold Rules from SQL
    for _, rule in df_rules.iterrows():
        val = readings[rule["parameter"]]
        thresh = rule["threshold"]
        op = rule["operator"]

        if (op == "<" and val < thresh) or (op == ">" and val > thresh):
            alerts.append({
                "Severity": rule["severity"],
                "Subsystem": rule["subsystem"],
                "Fault": rule["fault_name"],
                "Reading": f"{val} (Threshold: {op} {thresh})",
                "Solution": rule["recommended_solution"]
            })

    # 2. Predictive Overhaul / Wear Life Check
    if hours >= 600:
        alerts.append({
            "Severity": "PREDICTIVE",
            "Subsystem": "General Overhaul",
            "Fault": "Exceeded / Approaching TBO (600+ hrs)",
            "Reading": f"{hours} hrs",
            "Solution": "Schedule depot-level overhaul: inspect cylinder liners, piston rings, crankshaft bearings, and supercharger drive."
        })
    elif hours >= 500:
        alerts.append({
            "Severity": "PREDICTIVE",
            "Subsystem": "Preventive Service",
            "Fault": "High-Hour Wear Advisory (500+ hrs)",
            "Reading": f"{hours} hrs",
            "Solution": "Perform oil spectrographic analysis, check valve clearances, and clean cyclone air cleaner tubes."
        })

    return alerts

# --- UI LAYOUT ---
st.title("🛡️ V-46 Tank Engine — Fault Analysis & Predictive Maintenance")
st.markdown("Real-time telemetry diagnostics, fault isolation, and repair guidance powered by **Python, SQLite & Pandas**.")

# Sidebar: Live Telemetry Input Form
st.sidebar.header("🔧 Enter Engine Telemetry")
with st.sidebar.form("telemetry_form"):
    engine_serial = st.text_input("Engine Serial Number", value="V46-IND-005")
    operating_hours = st.number_input("Operating Hours (TBO: 600h)", min_value=0.0, max_value=2000.0, value=420.0, step=10.0)
    rpm = st.slider("Engine RPM", min_value=600, max_value=2200, value=1800, step=50)
    oil_pressure = st.number_input("Oil Pressure (kgf/cm²) [Normal: > 2.2]", min_value=0.0, max_value=10.0, value=3.5, step=0.1)
    coolant_temp = st.number_input("Coolant Temp (°C) [Normal: < 112]", min_value=20.0, max_value=150.0, value=90.0, step=1.0)
    exhaust_temp = st.number_input("Exhaust Gas Temp (°C) [Normal: < 620]", min_value=100.0, max_value=900.0, value=500.0, step=10.0)
    boost_pressure = st.number_input("Supercharger Boost (bar) [Normal: > 0.55]", min_value=0.0, max_value=2.0, value=0.70, step=0.05)
    air_pressure = st.number_input("Air Start Pressure (kgf/cm²) [Normal: > 85]", min_value=0.0, max_value=160.0, value=115.0, step=5.0)

    submitted = st.form_submit_button("Run Diagnostics & Save Log")

# Process New Entry
if submitted:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO engine_telemetry 
        (engine_serial, operating_hours, rpm, oil_pressure_kgf, coolant_temp_c, exhaust_temp_c, boost_pressure_bar, air_start_pressure_kgf)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (engine_serial, operating_hours, rpm, oil_pressure, coolant_temp, exhaust_temp, boost_pressure, air_pressure))
    conn.commit()
    conn.close()

    st.subheader(f"📋 Diagnostic Result for {engine_serial}")
    results = evaluate_engine(engine_serial, operating_hours, rpm, oil_pressure, coolant_temp, exhaust_temp, boost_pressure, air_pressure)

    if not results:
        st.success(f"✅ **ENGINE HEALTHY / COMBAT-READY** — All parameters for `{engine_serial}` ({operating_hours} hrs) are within nominal V-46 limits.")
    else:
        for item in results:
            if item["Severity"] == "CRITICAL":
                st.error(f"🚨 **[CRITICAL] {item['Subsystem']} — {item['Fault']}** | Reading: `{item['Reading']}`\n\n**Action:** {item['Solution']}")
            elif item["Severity"] == "WARNING":
                st.warning(f"⚠️ **[WARNING] {item['Subsystem']} — {item['Fault']}** | Reading: `{item['Reading']}`\n\n**Action:** {item['Solution']}")
            else:
                st.info(f"ℹ️ **[PREDICTIVE / ADVISORY] {item['Subsystem']} — {item['Fault']}** | Reading: `{item['Reading']}`\n\n**Action:** {item['Solution']}")

st.divider()

# Tabs for Fleet History & Fault Knowledge Base
tab1, tab2 = st.tabs(["📊 Fleet Telemetry Logs & Export", "📖 V-46 Fault Rules Knowledge Base"])

with tab1:
    conn = get_connection()
    df_fleet = pd.read_sql_query("SELECT * FROM engine_telemetry ORDER BY log_id DESC", conn)
    conn.close()

    # Quick Fleet Metrics
    col1, col2, col3 = st.columns(3)
    col1.metric("Total Logs Recorded", len(df_fleet))
    col2.metric("Engines Over 500 Hours", len(df_fleet[df_fleet["operating_hours"] >= 500]))
    col3.metric("Critical Oil/Temp Alerts", len(df_fleet[(df_fleet["oil_pressure_kgf"] < 2.2) | (df_fleet["coolant_temp_c"] > 112)]))

    st.dataframe(df_fleet, use_container_width=True)

    # Download CSV Button
    csv_data = df_fleet.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="⬇️ Download Telemetry Logs (CSV)",
        data=csv_data,
        file_name="v46_fleet_telemetry.csv",
        mime="text/csv"
    )

with tab2:
    conn = get_connection()
    df_kb = pd.read_sql_query("SELECT subsystem, fault_name, parameter, operator, threshold, severity, recommended_solution FROM fault_knowledge_base", conn)
    conn.close()
    st.dataframe(df_kb, use_container_width=True)