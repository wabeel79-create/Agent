@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Suppression de la base de TEST (data\kapsi_test.db). La base de production n'est pas touchee.
if exist data\kapsi_test.db del /q data\kapsi_test.db
echo Termine. Relancez demarrer_test.bat pour recreer les 28 entreprises de demonstration.
pause
