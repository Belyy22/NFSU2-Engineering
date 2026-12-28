# Paquete 0.7.0-alpha — actualización y pruebas

## Actualizar la instalación que ya tiene tus datos

1. Detené el servicio anterior (Ctrl+C en su ventana).
2. Realizá una copia de seguridad de `%LOCALAPPDATA%\NFSU2Engineering`.
3. Extraé el ZIP completo en una carpeta fija.
4. Ejecutá `INSTALAR-0.7.0-ALPHA.bat`.
5. Seleccioná la carpeta de la extensión **NFSU2 Engineering Local Bridge** que ya está cargada en Brave/Chrome.
6. Seleccioná la carpeta de **U2 Mod Loader**, la que contiene su propio `manifest.json`.
7. Recargá Bridge y U2 Mod Loader desde la página de extensiones del navegador.
8. Ejecutá `INICIAR.bat` y abrí `http://127.0.0.1:8765`.

`INICIAR.bat` utiliza la ubicación normal de Windows:

`%LOCALAPPDATA%\NFSU2Engineering\engineering.sqlite3`

Por lo tanto, continúa usando el historial existente. El paquete no contiene una copia de esa base ni la reemplaza. La migración SQLite es aditiva; aun así, conservá la copia de seguridad antes de actualizar.

El instalador valida el nombre y la clave de Bridge antes de copiar archivos. La clave se conserva para mantener el mismo ID de extensión y el almacenamiento local del navegador. No desinstala extensiones, no borra datos del navegador y no elimina entradas existentes del manifiesto de U2 Mod Loader. Crea una copia de seguridad del manifiesto antes de modificarlo.

## Pruebas aisladas opcionales

Si querés probar una base vacía sin mezclarla con tu historial, ejecutá `INICIAR-PRUEBAS.bat`. Esa opción utiliza exclusivamente:

`%TEMP%\NFSU2Engineering-Test-Corregido\NFSU2Engineering\engineering.sqlite3`

No utiliza ni modifica la base habitual. Para reiniciar solamente esos datos temporales, cerrá el servicio y ejecutá `REINICIAR-BASE-PRUEBAS.bat`. No uses ese reinicio sobre la instalación normal.

## Contenido

- `service\`: servicio local y dashboard.
- `extension\`: Bridge actualizado de NFSU2 Engineering.
- `u2-modloader-addon\`: complemento espacial para U2 Mod Loader.
- `INSTALAR-0.7.0-ALPHA.bat`: instalador unificado de Bridge y U2 Mod Loader.
- `INICIAR.bat`: inicio normal, conserva la ruta habitual de datos.
- `INICIAR-PRUEBAS.bat`: inicio opcional con base aislada.
- `REINICIAR-BASE-PRUEBAS.bat`: reinicio exclusivo de la base temporal.

No guardes un Default de fábrica hasta confirmar que el vehículo conserva realmente todos los valores originales.
