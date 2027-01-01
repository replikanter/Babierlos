@echo off
rem Babierlos v1.14.1 - Word-Diagnose (zeigt nur den Aufbau, keinen Text)
rem Autor: Bernhard Lickert, entwickelt mit Claude (Anthropic) - (c) 2026 - ohne Gewaehr
chcp 65001 >nul
py "%~dp0doc_diagnose.py" %*
if errorlevel 9009 python "%~dp0doc_diagnose.py" %*
echo.
pause
