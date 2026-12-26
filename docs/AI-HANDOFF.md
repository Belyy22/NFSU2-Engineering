# Guía para continuar el proyecto con otra IA

## Qué es el proyecto

NFSU2 Engineering analiza telemetría real de NFSU2 Online / Revived para aprender cómo se comporta cada vehículo y configuración. El objetivo final incluye trayectorias espaciales acumulativas, análisis de maniobras y recomendaciones de reglaje.

## Cómo empezar

1. Leer este archivo y el README.
2. Leer ROADMAP.md.
3. Leer toda la documentación de docs/.
4. Revisar el código y los commits más recientes antes de proponer cambios.
5. Confirmar cuál es la versión instalada por el usuario y compararla con `application/VERSION.txt` y el changelog.
6. No asumir que las notas históricas describen el código actual.

## Estado de recuperación

El código de NFSU2 Engineering Local 0.6.6-alpha fue importado en `application/` desde el ZIP inspeccionado. `application/VERSION.txt` es la fuente de versión; ejecuta `python application/tools/sync_version.py --check` para revisar los campos derivados del manifest. La identidad de desarrollo se fija mediante la clave pública `key` del manifest; no agregar claves privadas al repositorio. La integración con U2 Mod Loader sigue pendiente.

## Estado actual — 2026-12-26

- La implementación 0.6.6-alpha fue publicada en `belyy22-nfsu2-source-import`, commit `7276aa716a61461e4b152642818eaa70b2e0da11`. `main` no se modificó.
- La rama actual de corrección es `fix/local-api-access-control`, derivada de la importación. No hacer merge a `main` sin revisión y aprobación.
- La versión de aplicación de esta rama es 0.6.7-alpha.
- El servidor valida Host exacto para solicitudes GET, exige el origen del dashboard para los GET de datos, limita `/api/health` al dashboard o a la extensión, y convierte backup en POST sólo desde el dashboard.
- `/api/backup` por GET ya no ejecuta una copia; el dashboard actualizado usa POST.
- `start_hidden.vbs` intenta `py -3` y recurre a `python`. Verificar el comportamiento real del inicio automático en Windows.
- El parche no modifica la base de datos, el esquema, las muestras, los filtros, la segmentación ni la captura. No se ejecutó contra la base real.
- La integración con U2 Mod Loader (`carPos`, `carVel`, `carRows`, `carForward`) sigue pendiente. No se inventan trayectorias ni predicciones.
- La instalación real y la captura en NFSU2 todavía no se han probado con 0.6.7-alpha.

## Validación efectivamente ejecutada

- Para 0.6.6-alpha, Copilot reportó 9 pruebas automatizadas aprobadas en Windows, además de JSON, sincronización de versión, sintaxis JavaScript, ZIP y `git diff --check`. Ese resultado corresponde al commit de importación y no valida el parche nuevo.
- El workflow `.github/workflows/local-app-tests.yml` ejecutó correctamente en Windows Server 2025, Python 3.13 y Node 22 para el commit `2b99c0864c3047ab8df66acdb83e9a8468c9521b`.
- `python -m unittest discover -s application/tests -v`: **14 pruebas aprobadas** (incluye las cinco pruebas HTTP nuevas). El segundo run terminó limpio, sin errores de logging.
- `python -m json.tool application/extension/manifest.json`, `python application/tools/sync_version.py --check` y `node --check` para los cuatro JavaScript: aprobados.
- Resultado CI: https://github.com/Belyy22/NFSU2-Engineering/actions/runs/51985360724
- Las pruebas usan almacenamiento temporal. No abrieron ni migraron la base real del usuario.
- No se inició el servicio contra los datos reales, no se migró la base del usuario, y no se probó NFSU2 Revived ni la extensión cargada en una sesión del juego.

## Entorno conocido

- Windows 11.
- Navegador Chromium/Brave.
- Python local para el servicio.
- Servicio local histórico en 127.0.0.1:8765.
- SQLite en %LOCALAPPDATA%\NFSU2Engineering\engineering.sqlite3.
- NFSU2 Online / Revived en nfsu2.xyz.
- U2 Mod Loader instalado y confirmado funcional por el usuario.

## Restricciones importantes

- El usuario juega con teclado, no volante/pedales.
- Las recomendaciones deben basarse en telemetría del juego y distinguir teoría de evidencia.
- No pedirle al usuario que inspeccione miles de líneas CSV manualmente; construir diagnósticos legibles.
- Dar pasos concretos y cortos para instalaciones y pruebas.
- No borrar ni recrear la base de datos.
- No afirmar que la base queda byte-por-byte intacta al iniciar: el servidor aplica schema/migraciones y marca sesiones viejas como interrumpidas.
- Antes de instalación, ejecutar la suite completa de 0.6.7-alpha en Windows y verificar manualmente dashboard, emparejamiento y backup desde el navegador local.
- No probar/instalar sobre la base real sin autorización explícita y una copia de seguridad previa.
- No apuntar pruebas a `%LOCALAPPDATA%\NFSU2Engineering`; usar directorios temporales para base y secretos.
- No versionar tokens DPAPI, logs, bases locales, telemetría ni bytecode.
- No cambiar filtros/umbrales por intuición.
- No confundir el ángulo de dirección con la trayectoria real durante un derrape.
- No afirmar que un widget, API o release está listo sin haberlo probado.

## Cómo colaborar

- Explicar el motivo de cada cambio técnico.
- Mantener un changelog por versión.
- Ejecutar pruebas de sintaxis y pruebas de integración pertinentes.
- Antes de proponer instalación: revisar el autoarranque en Windows, ejecutar las pruebas HTTP nuevas y verificar el funcionamiento del dashboard/backup antes de instalar.
- Documentar campos, unidades y fuentes.
- Separar commits funcionales y cambios de documentación.
- Mantener los datos personales fuera del repositorio.
