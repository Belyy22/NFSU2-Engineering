@echo off
setlocal
title NFSU2 Engineering - Reiniciar base de pruebas
set "TEST_ROOT=%TEMP%\NFSU2Engineering-Test-Corregido\NFSU2Engineering"
echo Esto elimina UNICAMENTE la base de pruebas 0.7.0-alpha:
echo %TEST_ROOT%\engineering.sqlite3
echo.
echo No toca la instalacion estable ni otras versiones.
echo Cierra primero la ventana del servicio.
echo.
choice /C SN /N /M "Escribe S para borrar la base de pruebas o N para cancelar: "
if errorlevel 2 exit /b 0
if exist "%TEST_ROOT%" rmdir /s /q "%TEST_ROOT%"
echo.
echo Base de pruebas reiniciada. Se creara vacia al iniciar la aplicacion.
pause
