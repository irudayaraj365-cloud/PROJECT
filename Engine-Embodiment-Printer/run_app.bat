@echo off
cd /d "%~dp0"
py v46_component_serial_generator.py
if errorlevel 1 pause
