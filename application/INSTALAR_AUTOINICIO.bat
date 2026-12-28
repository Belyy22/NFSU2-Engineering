@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install_autostart.ps1"
if errorlevel 1 (echo No se pudo crear el acceso directo.& pause & exit /b 1)
echo Listo. El servicio se iniciara al entrar a Windows.
echo Para iniciarlo ahora, ejecuta INICIAR.bat.
pause
