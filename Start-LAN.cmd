@echo off
setlocal
cd /d "%~dp0"
set "PKS_LAN_CONFIG=private\lan-v3.json"
where py >nul 2>nul
if errorlevel 1 goto python_missing
py -3 -c "import fastapi, uvicorn, websockets, openpyxl" >nul 2>nul
if errorlevel 1 goto dependencies_missing
if exist "%PKS_LAN_CONFIG%" goto run
py -3 lan.py --config "%PKS_LAN_CONFIG%" --init
if errorlevel 1 goto failed
start "" notepad "%PKS_LAN_CONFIG%"
:run
echo Quan tri: http://localhost:8000
echo Cac may khac: dung dia chi IPv4 cua may nay va cong 8000.
py -3 lan.py --config "%PKS_LAN_CONFIG%" --host 0.0.0.0
if errorlevel 1 goto failed
exit /b 0
:python_missing
echo Can cai Python 3 kem Python Launcher tren may chu LAN.
goto failed
:dependencies_missing
echo Can chuan bi goi phu thuoc tu requirements.txt truoc khi chay ngoai tuyen.
:failed
pause
exit /b 1
