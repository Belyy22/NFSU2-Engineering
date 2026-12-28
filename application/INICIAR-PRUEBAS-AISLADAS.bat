@echo off
setlocal
title NFSU2 Engineering - PRUEBAS AISLADAS

rem Fuerza el uso de la base de datos temporal de pruebas.
rem No utiliza %LOCALAPPDATA% normal del usuario.
set "LOCALAPPDATA=%TEMP%\NFSU2Engineering-Test-Corregido"

cd /d "%~dp0service"

echo ==================================================
echo NFSU2 ENGINEERING - PRUEBAS AISLADAS
echo ==================================================
echo.
echo Base de datos seleccionada:
echo %LOCALAPPDATA%\NFSU2Engineering\engineering.sqlite3
echo.
echo Verifica que la ruta anterior sea la base temporal
echo que ya respaldaste. La instalacion estable queda
echo fuera de este entorno.
echo.
pause
echo.
echo Iniciando servicio...
echo.

py -3 server.py --no-browser
if errorlevel 1 (
    echo.
    echo El inicio con py -3 fallo. Intentando con python...
    python server.py --no-browser
)

echo.
echo El servicio termino. Si hubo un error, revisa el mensaje anterior.
pause
