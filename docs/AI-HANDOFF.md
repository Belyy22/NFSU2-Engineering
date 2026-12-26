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

## Estado actual y auditoría de traspaso — 2026-12-26

- Implementación en la rama de trabajo `belyy22-nfsu2-source-import`; verificar `git status`, `git log` y la rama remota antes de continuar o publicar. `main` no debe modificarse.
- Aplicación, pruebas y documentación están en el worktree; aún no se ha probado la instalación en el PC del usuario ni la captura en el juego.
- La auditoría encontró que las rutas GET de summary, sessions, configs, episodes, current, maps, runs, run, learning y changes no comprueban `Host`, origen ni token. `/api/backup` tampoco los comprueba y crea una copia al recibir GET. El servidor está configurado para enlazar `127.0.0.1`, pero eso no cierra por sí solo el riesgo de DNS rebinding. **No recomendar la instalación hasta revisar y proteger esos endpoints**; en particular, proteger los GET de datos y cambiar backup a un método/flujo explícito con controles adecuados.
- `Store` conecta SQLite al arrancar, ejecuta `SCHEMA` con `CREATE TABLE IF NOT EXISTS`, activa WAL y aplica migraciones aditivas. `_close_stale()` actualiza sesiones activas antiguas a `interrupted`. No elimina la base ni sus filas históricas, pero el primer arranque sí puede escribirla. El usuario requiere preservación de datos: hacer copia de seguridad antes de instalación real y mantener las pruebas aisladas en temporales.
- Los scripts de inicio usan rutas relativas compatibles con `application/` cuando se copia el contenido de esa carpeta a la ubicación de instalación. `start_hidden.vbs` depende de `py -3`, mientras que `INICIAR.bat` también admite `python`; el autoarranque puede fallar en equipos sin el lanzador `py`. Revisar/corregir antes de recomendar autoarranque.
- La importación excluyó el `.pyc` del ZIP y el código ya no lleva la clave fija. La base, tokens DPAPI, logs, telemetría y bytecode están ignorados; comprobar `git status --untracked-files=all` y escanear antes de cada commit.
- El token del servicio se protege con Windows DPAPI y la extensión lo persiste en `chrome.storage.local`. Los códigos de emparejamiento son temporales, de un solo uso, renovables y se regeneran en memoria después de reiniciar el servicio. Reemparejar reemplaza el token activo. Esto no protege contra procesos maliciosos que ya ejecuten como el mismo usuario de Windows.
- El `manifest.key` es una clave pública para fijar el ID de desarrollo desempaquetado; no hay clave privada en el repositorio. No supone autorización para firmar/publicar un CRX. La nueva identidad puede diferir de la extensión instalada anteriormente y requiere recargarla y emparejar de nuevo.

## Validación efectivamente ejecutada

- `python -m unittest discover -s application/tests -v`: 9 pruebas pasaron; usan directorios temporales para SQLite, log y token, y cubren emparejamiento, caducidad, uso único, renovación/rotación, origen/token no válido, regeneración tras reinicio, DPAPI, clave pública del manifest y migración que preserva filas de prueba.
- `python -m json.tool application/extension/manifest.json`: pasó.
- `python application/tools/sync_version.py --check`: pasó para `0.6.6-alpha`.
- Sintaxis JavaScript de `bridge.js`, `popup.js`, `service-worker.js` y `dashboard/app.js`: pasó al parsear con Brave headless/browser. Node no está instalado en el entorno.
- ZIP original: CRC (`testzip`) y rutas de las 21 entradas pasaron.
- `git diff --check`: pasó en la auditoría previa a este handoff.
- No se inició el servicio contra los datos reales, no se migró la base del usuario, y no se probó NFSU2 Revived ni la extensión cargada en una sesión del juego. No afirmar esas validaciones.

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
- Antes de instalación, resolver el control de acceso de GET/backup y verificar con pruebas HTTP que los datos locales no se exponen a orígenes no autorizados.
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
- Antes de proponer instalación: proteger endpoints GET locales, revisar el autoarranque cuando falta `py -3`, y añadir una prueba explícita para cada endpoint que deba quedar protegido.
- Documentar campos, unidades y fuentes.
- Separar commits funcionales y cambios de documentación.
- Mantener los datos personales fuera del repositorio.
