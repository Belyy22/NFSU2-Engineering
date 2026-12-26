# NFSU2 Engineering Local — v0.6.7-alpha

## Novedades
- Nueva capa de recorridos completos, independiente de los episodios de maniobra.
- Un recorrido se cierra después de 3,5 segundos continuos por debajo de 3,5 km/h.
- La reproducción respeta los tiempos entre muestras y muestra velocidad, yaw, slip, G lateral y motivo de calidad.
- Se guardan las muestras de conducción aunque estén excluidas del aprendizaje.
- El puente conserva campos candidatos de posición para auditar qué coordenadas ofrece el feed.
- Migración SQLite aditiva: no borra ni modifica muestras, sesiones, episodios, perfiles o comparaciones existentes.

## Importante
La trayectoria espacial todavía no se dibuja porque el esquema exacto de posición del feed no está confirmado. El panel muestra los campos candidatos encontrados. No se fabrica una ruta a partir de datos incompletos. La vista actual permite inspeccionar la secuencia temporal y la velocidad real registrada.

## Instalación
Para instalar desde el repositorio, copiá el contenido de `application/` a la carpeta local del
programa. Conservá la base de datos en `%LOCALAPPDATA%\NFSU2Engineering`; no la reemplaces ni la
borres. Antes de actualizar una instalación real, realiza una copia de seguridad local.

Después de iniciar el servicio, abre el dashboard, pulsa **Mostrar código temporal** y pega el
código en el popup de la extensión. Cada código dura cinco minutos y se acepta una sola vez. El
servicio protege el token persistente mediante Windows DPAPI; la extensión lo guarda en
`chrome.storage.local`. Los códigos pendientes se regeneran al reiniciar el servicio y también se
pueden renovar desde el dashboard.

La extensión tiene un ID de desarrollo estable, derivado de la clave pública `key` del manifest.
La clave privada no se distribuye. Esta configuración permite cargar la extensión desempaquetada;
no permite crear una publicación firmada para Chrome Web Store.

Las pruebas automatizadas se ejecutan con `python -m unittest discover -s application/tests -v`.
Usan directorios y bases temporales, no la base de la instalación.

Para cambiar la versión de la aplicación, actualiza `VERSION.txt` y ejecuta
`python application/tools/sync_version.py` desde la raíz del repositorio. El servidor y las
interfaces leen esa versión; el script deriva el formato numérico requerido por Chromium.
Las dos HUD mantienen sus versiones independientes, ya que son componentes con ciclos distintos.


## 0.6.5-alpha — diagnóstico espacial
- Inspección automática de campos numéricos y vectores del feed, incluidos campos anidados.
- Resumen agregado por recorrido para detectar posibles coordenadas sin revisar miles de muestras.
- Conservación de objetos candidatos y esquema de campos para validar posición, orientación y sistema de coordenadas.
- La capa de predicciones permanece bloqueada hasta validar posición real y reunir recorridos comparables; no genera resultados inventados.


## v0.6.6-alpha — corrección de carga de recorridos
- Corrige el `NameError` por el módulo `re` faltante al ordenar el resumen de campos espaciales.
- No cambia la captura, la base de datos, los filtros ni los datos existentes.


## v0.6.7-alpha — protección de la API local
- Todos los GET de la API, salvo el estado mínimo, requieren el origen exacto del dashboard local.
- El servidor valida el encabezado Host exacto para bloquear acceso mediante dominios de DNS rebinding.
- El endpoint de estado sólo admite el dashboard local o la extensión.
- La copia de seguridad ahora es POST y sólo se acepta desde el dashboard local; GET ya no ejecuta operaciones.
- El inicio oculto intenta `py -3` y usa `python` como alternativa.
- Se agregan pruebas HTTP para origen, Host, endpoints GET y backup. Las pruebas usan directorios temporales.

Estas protecciones no son una defensa frente a malware o procesos que ya se ejecutan como el mismo usuario de Windows. Mantén el servicio ligado a 127.0.0.1 y no publiques el puerto.
