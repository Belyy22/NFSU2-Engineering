@echo off
setlocal
title NFSU2 Engineering 0.7.0-alpha - Pruebas
set "LOCALAPPDATA=%TEMP%\NFSU2Engineering-Test-Corregido"
cd /d "%~dp0service"

echo ================================================
echo NFSU2 ENGINEERING 0.7.0-ALPHA - PRUEBAS
echo ================================================
echo.
echo Base de datos aislada:
echo %LOCALAPPDATA%\NFSU2Engineering\engineering.sqlite3
echo.
echo La instalacion estable y sus datos no se utilizan.
echo Esta ventana debe permanecer abierta mientras juegas.
echo.

where py >nul 2>nul
if not errorlevel 1 (
  start "NFSU2 Engineering 0.7.0-alpha" cmd /k py -3 server.py --no-browser
) else (
  where python >nul 2>nul
  if errorlevel 1 (
    echo ERROR: No encuentro Python. Se necesita Python 3.10 o posterior.
    pause
    exit /b 1
  )
  start "NFSU2 Engineering 0.7.0-alpha" cmd /k python server.py --no-browser
)

timeout /t 3 /nobreak >nul
start "" "http://127.0.0.1:8765"
echo Panel abierto en el navegador.
echo Si el servicio muestra un error, copia el texto de su ventana.
