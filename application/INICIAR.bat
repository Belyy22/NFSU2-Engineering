@echo off
setlocal
title NFSU2 Engineering Local - Servicio
cd /d "%~dp0service"
echo ==================================================
echo  NFSU2 ENGINEERING LOCAL - INICIO Y DIAGNOSTICO
echo ==================================================
echo.
set "PYTHON_CMD="
where py >nul 2>nul
if not errorlevel 1 set "PYTHON_CMD=py -3"
if not defined PYTHON_CMD (
  where python >nul 2>nul
  if not errorlevel 1 set "PYTHON_CMD=python"
)
if not defined PYTHON_CMD (
  echo ERROR: No encuentro Python ni el lanzador py.
  echo Instala Python 3.10 o posterior desde https://www.python.org/downloads/windows/
  echo Marca la opcion para agregar Python al PATH.
  echo.
  pause
  exit /b 1
)
echo Comando detectado: %PYTHON_CMD%
%PYTHON_CMD% --version
if errorlevel 1 (
  echo ERROR: Windows encontro el comando, pero no pudo ejecutar Python.
  echo.
  pause
  exit /b 1
)
%PYTHON_CMD% -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)"
if errorlevel 1 (
  echo ERROR: Se necesita Python 3.10 o posterior.
  echo.
  pause
  exit /b 1
)
echo.
echo Iniciando el servicio. Esta ventana debe permanecer abierta.
echo Panel: http://127.0.0.1:8765
echo Si aparece un error, copia el texto o toma una captura.
echo ==================================================
echo.
%PYTHON_CMD% server.py --no-browser
set "RESULT=%ERRORLEVEL%"
echo.
echo ==================================================
echo El servicio termino. Codigo de salida: %RESULT%
echo Log: %LOCALAPPDATA%\NFSU2Engineering\service.log
echo ==================================================
pause
exit /b %RESULT%
