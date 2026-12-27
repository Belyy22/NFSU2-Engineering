# Paquete de pruebas 0.7.0-alpha

## Una sola instalacion

1. Extrae el ZIP completo en una carpeta fija, por ejemplo \`NFSU2-Engineering-0.7.0-alpha\`.
2. Ejecuta \`INSTALAR-0.7.0-ALPHA.bat\`.
3. En el primer selector, elige la carpeta de la extension **NFSU2 Engineering Local Bridge** que esta cargada en Brave/Chrome.
4. En el segundo selector, elige la carpeta de **U2 Mod Loader**, la que contiene su propio \`manifest.json\`.
5. Cuando termine correctamente, ejecuta \`INICIAR-PRUEBAS.bat\`.
6. El panel se abre en \`http://127.0.0.1:8765\`.

El instalador valida el nombre y la clave de Bridge antes de copiar archivos. La clave se conserva para mantener el mismo ID de extension y el almacenamiento local del navegador. No desinstala extensiones, no borra datos del navegador y no elimina entradas existentes del manifiesto de U2 Mod Loader. Crea una copia de seguridad del manifiesto antes de modificarlo.

## Base de datos

La base de datos de esta version queda aislada en:

\`%TEMP%\\NFSU2Engineering-Test-Corregido\\NFSU2Engineering\\engineering.sqlite3\`

No utiliza la base de datos normal de Windows ni la de la instalacion estable. Para reiniciar SOLO los datos de esta prueba, cierra el servicio y ejecuta \`REINICIAR-BASE-PRUEBAS.bat\`. La aplicacion vuelve a crear la base vacia al iniciar.

## Contenido

- \`service\\\`: servicio local y dashboard.
- \`extension\\\`: Bridge actualizado de NFSU2 Engineering.
- \`u2-modloader-addon\\\`: complemento espacial para U2 Mod Loader.
- \`INSTALAR-0.7.0-ALPHA.bat\`: instalador unificado.
- \`INICIAR-PRUEBAS.bat\`: inicio de la version aislada.
- \`REINICIAR-BASE-PRUEBAS.bat\`: reinicio controlado de la base de pruebas.

No guardes un Default de fabrica hasta confirmar que el vehiculo conserva realmente todos los valores originales.
