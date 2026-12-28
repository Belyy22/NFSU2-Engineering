# Arquitectura del proyecto

## Propósito

NFSU2 Engineering es una herramienta local para observar el comportamiento real del vehículo en NFSU2 Online / Revived y aprender de recorridos repetidos. La prioridad es preservar datos y distinguir mediciones, inferencias e hipótesis.

## Arquitectura de la aplicación importada

La versión recuperada 0.6.6-alpha vive en `application/` y tiene estos componentes:

1. **Juego / página Revived**: expone feeds de telemetría.
2. **Extensión del navegador**: escucha feeds, compacta muestras y las envía al servicio local.
3. **Servicio Python local**: recibe lotes HTTP en 127.0.0.1:8765.
4. **SQLite local**: almacena muestras, recorridos, episodios, configuraciones y estadísticas.
5. **Dashboard web local**: consulta APIs del servicio y presenta recorridos, diagnóstico y aprendizaje.

Rutas actuales:
- `application/extension/bridge.js`
- `application/extension/manifest.json`
- `application/extension/popup.html`, `popup.js`, `service-worker.js`
- `application/hud/`
- `application/service/server.py` y `auth.py`
- `application/service/dashboard/app.js`, `index.html`, `style.css`
- `application/VERSION.txt` (versión canónica)

El bytecode Python fue excluido durante la importación.

## Emparejamiento local

El servicio genera en memoria un código aleatorio con vencimiento de cinco minutos. El dashboard local lo muestra sólo tras una acción del usuario; cada código se acepta una vez. Un reinicio descarta cualquier código pendiente y genera uno nuevo. El usuario puede regenerarlo desde el dashboard.

Al emparejar, el servicio genera un token criptográficamente aleatorio y persiste únicamente su forma protegida por Windows DPAPI, con alcance al usuario actual, en `%LOCALAPPDATA%\NFSU2Engineering\bridge-token.dpapi`. La extensión conserva el token en `chrome.storage.local`. Reemparejar reemplaza el token anterior; si se pierde el almacenamiento del navegador, se obtiene un código nuevo y se repite el emparejamiento.

Las rutas POST de telemetría y rutas exigen simultáneamente el origen de la extensión derivado de la clave pública de `manifest.json`, el encabezado del token y el host loopback esperado. El servidor no admite CORS para otros orígenes y nunca registra el token. DPAPI protege el token persistente del servicio frente a lectura desde otro usuario de Windows; no protege frente a procesos maliciosos que ya ejecuten como el mismo usuario. El token del navegador queda dentro del perfil local de Chromium.

La clave pública `manifest.key` fija el ID de la extensión desempaquetada. No se conserva una clave privada en el repositorio. La publicación firmada de un CRX/Chrome Web Store requeriría una clave privada compatible gestionada fuera del repositorio; no está incluida en esta importación.

## Persistencia

La base local se ubica en:

%LOCALAPPDATA%\NFSU2Engineering\engineering.sqlite3

La base es información local del usuario y **no debe versionarse en Git**.

Tablas conocidas en una rama anterior:
- drive_runs
- drive_samples
- tablas de episodios, configuraciones, perfiles y rutas (nombres y esquema completos por verificar).

Las migraciones deben ser aditivas cuando sea posible, con copia de seguridad previa y sin borrar sesiones.

## Flujo de datos esperado

Juego → puente de telemetría → servicio local → SQLite → API local → dashboard

Para datos espaciales, existe un complemento independiente de U2 Mod Loader:

U2 Mod Loader (mod de solo lectura) → `window.postMessage` → puente local → servicio → SQLite

El complemento lee posición mundial en metros, velocidad vectorial en m/s y orientación. El puente conserva instantáneas recientes y las asocia a cada muestra Revived por cercanía temporal (hasta 250 ms); registra también la edad de la asociación. El servidor conserva el JSON espacial tanto en `samples` como en `drive_samples`. La integración no modifica memoria, física, controles ni reglajes del juego.

El campo `profile` identifica el reglaje Dyno activo (Drift, Circuit, etc.), no el lugar ni la modalidad de actividad. Mapa, zona, pista y tipo de carrera son dimensiones separadas.

La versión importada sólo inspecciona campos candidatos del feed para diagnóstico. La API espacial de U2 Mod Loader no está integrada todavía.

## Separación de responsabilidades

- **Captura**: conservar muestras del feed, incluso cuando luego sean excluidas del aprendizaje.
- **Calidad**: marcar por qué una muestra no sirve para una estadística determinada.
- **Segmentación**: agrupar muestras en sesiones, recorridos y episodios.
- **Aprendizaje**: usar episodios comparables y evitar pseudo-replicación por muestras correlacionadas.
- **Visualización**: mostrar datos observados sin convertir gráficos en evidencia física no validada.
- **Recomendaciones**: expresar tendencias con incertidumbre y trazabilidad.

## Reglas de ingeniería

- No sobrescribir la base de datos al actualizar.
- No cambiar umbrales de segmentación sin analizar distribuciones y casos reales.
- No confundir velocidad longitudinal con velocidad total.
- No inferir coordenadas a partir de aceleración o ángulo de dirección.
- No afirmar causalidad a partir de comparaciones observacionales.
- Toda nueva propiedad de feed debe registrar ruta, tipo, unidad conocida/desconocida y validación.


## Modelo de análisis aprobado

La arquitectura lógica debe mantener tres escalas que comparten muestras originales:

1. **Microanálisis**: respuesta inmediata a controles y combinaciones de controles.
2. **Macroanálisis**: evolución de maniobras completas.
3. **Largo plazo**: regiones físicas, tramos, vueltas, carreras y paseos.

La estabilidad no es un filtro general de calidad. Se mide junto con derrape, slip, yaw, correcciones, recuperación y pérdida de control. Las maniobras intencionalmente inestables siguen siendo analizables.

Las comparaciones condicionan por estado inicial, velocidad, controles y contexto pertinente. No deben exigir trayectoria o resultado final idénticos: la diferencia de velocidad, ángulo, trayectoria y recuperación puede ser el efecto del reglaje. Separar entrada del conductor, ángulo real de dirección, orientación, vector de movimiento y respuesta de yaw.

## Modelo de evidencia y predicción

El pipeline debe distinguir:
- telemetría observada;
- respuestas asociadas a una configuración;
- predicción de una propuesta;
- validación posterior de esa predicción.

El índice de confianza visible pertenece exclusivamente a la predicción: expresa cuánto respaldo existe para esperar que la reacción real se aproxime al resultado estimado. Debe depender de pruebas independientes pertinentes, consistencia, dispersión, cobertura contextual, calidad de señales e historial de validación. No equivale a mejora porcentual ni a número de muestras. No inflar confianza contando frames correlacionados como ensayos independientes.

La interfaz principal presenta conclusiones breves. Las muestras, distribuciones, episodios, procedencia y cálculos se mantienen accesibles en vistas de detalle («Ver más»), sin exigir al jugador leer registros crudos.

## Documento normativo

`docs/APP-GOALS.txt` contiene los objetivos aprobados por el usuario y las reglas para cambios futuros. Debe leerse antes de programar. Ninguna IA o colaborador puede cambiar o retirar esos objetivos sin consentimiento explícito del usuario.


## Motor inicial de microanálisis (implementación en progreso)

`application/service/analysis_engine.py` contiene primitivas puras y separadas de la API para:
- dividir la velocidad en bandas amplias relativas a la velocidad máxima de referencia y microintervalos escalables;
- representar combinaciones simultáneas de dirección, acelerador, freno, freno de mano y embrague;
- resumir respuestas observadas por microintervalo, firma de controles, superficie y dispositivo de entrada;\n- segmentar ventanas temporales cortas, registrar crecimiento del slip, variación de velocidad y reversiones de dirección como posibles correcciones;
- conservar indicadores de yaw y slip elevados en vez de descartarlos por inestabilidad;
- contar IDs de episodios distintos como unidades independientes de evidencia, sin tratar cada frame como una prueba.

La orden normalizada de dirección (`steer`) y el ángulo físico reportado (`steer_angle_deg`) permanecen separados. El motor no calcula aún ganancia dinámica, retardo de respuesta, controlabilidad, predicciones ni confianza. Esas funciones requieren validar convenciones, secuencias temporales y resultados con telemetría real.

El módulo ya consulta SQLite mediante `/api/interactions` y se presenta bajo demanda en la pestaña «Interacciones». La referencia de velocidad se calcula provisionalmente como el máximo observado en la base para el vehículo, paquete y perfil activos; no se presenta como velocidad máxima física verificada. Los resúmenes separan configuraciones para evitar mezclar respuestas de reglajes distintos. La validación con telemetría real sigue pendiente.
