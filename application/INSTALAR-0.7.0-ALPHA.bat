@echo off
setlocal
title NFSU2 Engineering 0.7.0-alpha - Instalador unificado
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0INSTALAR-PRUEBAS.ps1"
set "RESULT=%ERRORLEVEL%"
echo.
if not "%RESULT%"=="0" (
  echo La instalacion no se completo. No sigas con la prueba.
) else (
  echo Instalacion completada. Ejecuta INICIAR-PRUEBAS.bat para abrir el panel.
)
echo.
pause
exit /b %RESULT%
