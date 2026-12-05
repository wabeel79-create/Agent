@echo off
chcp 65001 >nul
title Kapsi-Q - MODE TEST (donnees fictives)
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe call installer.bat
if not exist data mkdir data
rem Base de test separee : la base de production (data\kapsi_q.db) n'est jamais touchee.
set KAPSI_DB=%~dp0data\kapsi_test.db
set KAPSI_CABINET=BIMCOT (TEST)
set PORT=8001
if not exist "%KAPSI_DB%" (
  echo Preparation de la base de test : 28 entreprises de demonstration...
  .venv\Scripts\python -m app.demo
)
echo.
echo   ============================================================
echo     Kapsi-Q - MODE TEST : entreprises fictives "(demo)"
echo     Ouvrir : http://localhost:%PORT%
echo     Documents d'exemple : dossier demo_documents
echo     Remettre la demo a zero : reinitialiser_test.bat
echo   ============================================================
echo   Ne fermez pas cette fenetre pendant la demonstration.
echo.
start "" http://localhost:%PORT%
.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port %PORT%
pause
