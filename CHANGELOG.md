## 0.7.1-alpha — mapa, consola y primera comparación de reglajes
- Se redujo el desenfoque de la capa de superficies de «Mapas y Zonas» para hacer más legible el rastro sin recuperar los bordes duros.
- El servicio ahora maneja desconexiones normales del cliente al enviar respuestas HTTP (incluido WinError 10053) sin imprimir trazas; otros errores de E/S siguen reportándose.
- La vista de reglajes incorpora comparación agrupada Default vs Actual, con valores normalizados y delta. No atribuye mejoras de rendimiento ni inventa predicciones.

## En desarrollo — corrección de superficies y muestras en el aire
- «Mapas y Zonas» deja de superponer la línea azul de recorrido: el mapa representa únicamente las superficies detectadas por las ruedas.
- El indicador explícito airborne se persiste por muestra con migración SQLite aditiva.
- Solo las ruedas con contacto confirmado aportan terreno; muestras airborne o sin ninguna rueda apoyada no crean celdas.
- «Recorridos» conserva su representación actual.

## En desarrollo — mejoras visuales de mapas y recorridos
- Mapas ampliables por tarjeta.
- Superficies sin bordes y con suavizado gaussiano leve.
- X roja en posiciones de impactos fuertes dentro del reproductor de Recorridos.
- Persistencia aditiva de impacto por muestra.

## En desarrollo — capa acumulativa de superficies del terreno
- Persistencia aditiva de `wheels.surface` y `wheels.ground` por muestra.
- Celdas de mapa de 2 m; carretera/asfalto prevalece visualmente y las superficies secundarias se conservan.
- Atenuación relativa basada en Z observada del vehículo, identificada como aproximación.
- Sin coordenadas inventadas para huellas individuales de rueda.

## [0.7.0-alpha] — Mapas acumulativos desde recorridos libres

### Fixed
- La pestaña Mapas y zonas ahora obtiene trazas de las posiciones XYZ persistidas en recorridos completos, incluso cuando el jugador circula en mundo abierto sin iniciar una carrera.
- Los grupos de mapa se construyen también desde `drive_runs`, no únicamente desde episodios o rutas de carrera.
- Se muestran las posiciones espaciales observadas y se conserva la ruta oficial del juego como referencia cuando no hay suficientes coordenadas reales.
- Los registros originales de `drive_samples` no se modifican ni se reducen; solo se limita el número de puntos enviado para la vista previa.

## [0.7.0-alpha] — Reproducción espacial interpolada

### Fixed
- El marcador del vehículo ya no salta entre posiciones de muestra: interpola XYZ entre las dos muestras que encierran el instante reproducido, usando sus marcas temporales reales.
- La orientación frontal y el vector de velocidad también se interpolan en el mismo instante; se normaliza la orientación para mantener una dirección válida.
- Los valores instantáneos de velocidad del feed, yaw, slip y G lateral se interpolan con la misma fracción temporal.
- La trayectoria completa continúa trazándose exclusivamente con posiciones XYZ observadas; la interpolación solo determina la posición visual entre dos observaciones consecutivas y no agrega puntos a la base de datos.

### Notes
- La reproducción sigue la línea temporal registrada. La distancia visual recorrida por segundo depende de las posiciones reales capturadas durante ese intervalo; no se fuerza una velocidad artificial ni se igualan desplazamientos entre muestras.
- La frecuencia de actualización visual pasa a 60 Hz aproximados para suavizar el movimiento sin modificar la cadencia ni los registros de captura.

# Changelog

## [0.7.0-alpha] — Corrección de mapas y primera trayectoria espacial

### Fixed
- Mapas y zonas se consolidan por identidad mapa + track; las áreas reportadas por Revived pasan a mostrarse como subdivisiones, evitando tarjetas repetidas por distrito.
- Los recuentos de episodios y sesiones se calculan como entidades distintas para evitar inflarlos por relaciones uno-a-muchos.

### Added
- El detalle de cada recorrido expone XYZ, vector de velocidad, vector frontal y edad de asociación desde U2 Mod Loader.
- El reproductor dibuja la trayectoria observada en XY mundial, en metros y con escala uniforme, y posiciona el marcador según el tiempo real de reproducción.
- Se muestran velocidad vectorial y cantidad de posiciones válidas junto a la velocidad del feed.
- La documentación distingue explícitamente la ruta declarada por Revived de la trayectoria observada del vehículo.

### Limitations
- La vista XY es una traza observada por recorrido; todavía no es un mapa topológico acumulativo ni una predicción de comportamiento.
- No se altera ni elimina ningún dato SQLite. Las muestras sin posición válida siguen apareciendo en el recorrido, pero no se conectan como coordenadas inventadas.

## [0.7.0-alpha] — Integración espacial inicial

### Added
- Complemento de solo lectura para U2 Mod Loader: captura posición mundial, vector velocidad y orientación mediante la API documentada.
- Canal `window.postMessage` entre el complemento U2 Mod Loader y el puente local, con emparejamiento temporal de hasta 250 ms.
- Diagnóstico de instantáneas recibidas y muestras con posición asociada en el popup de la extensión.
- Persistencia aditiva de JSON espacial y rutas de campos en cada muestra SQLite y en `drive_samples`.
- Prueba de integración para verificar la persistencia de coordenadas y su separación respecto del reglaje Dyno.

### Semantics
- `profile` representa el reglaje Dyno activo (Drift, Circuit, etc.); no representa mapa, zona ni actividad.
- Las coordenadas se conservan como observaciones en bruto hasta validar el movimiento, orientación y sincronización en el juego.

### Validation pending
- Instalar el complemento en la carpeta de U2 Mod Loader y comprobarlo en conducción real.
- Validar que posición, vector velocidad y orientación cambian de forma coherente y que la edad de asociación se mantiene dentro del margen.


## En desarrollo — revisión de Interacciones

- La vista enumera los vehículos históricos desde SQLite y permite elegir uno; no introduce un selector manual de perfiles.
- Los paquetes mecánicos y perfiles detectados permanecen separados dentro del análisis de cada vehículo.
- El recuento de episodios se calcula sobre todas las muestras consultadas, independientemente de las 250 ventanas visibles.
- Las ventanas no se fragmentan automáticamente al cruzar un microintervalo de velocidad o cambiar controles. Registran transiciones, bandas de velocidad inicial/final y reversiones de dirección.
- Los fragmentos de una o dos muestras permanecen visibles y se identifican como tales; no se presentan como maniobras completas.
- El análisis observacional conserva derrapes y muestras marcadas por calidad; no los elimina.


Todos los cambios relevantes del proyecto se documentarán aquí.

## [0.6.6-alpha] — 2026-12-26

### Added
- Fuente recuperada de la aplicación local bajo `application/`, excluyendo `__pycache__` y bytecode.
- Emparejamiento de extensión con códigos temporales, de un solo uso y regenerables.
- Persistencia del token del servicio cifrada mediante Windows DPAPI para el usuario actual.
- Versión canónica en `application/VERSION.txt` y sincronizador para los campos de versión del manifest.
- Identidad de desarrollo de extensión fijada con clave pública en `manifest.json`.
- Pruebas automatizadas de autenticación y aislamiento de datos para las pruebas.
- Integración de README de aplicación con enlaces y privacidad del repositorio.

### Notes
- Se preserva SQLite en `%LOCALAPPDATA%\NFSU2Engineering\engineering.sqlite3`; las pruebas usan almacenamiento temporal.
- La API espacial de U2 Mod Loader no se integra en esta versión.
- El ZIP original contenía una clave fija en código y un `.pyc`; ambos quedaron fuera de los archivos importados.
- La identidad pública permite cargar la extensión desempaquetada con un ID estable. Para distribuir una extensión firmada se necesita una clave privada compatible, que no está en el repositorio.


## [0.6.7-alpha] — 2026-12-26

### Security
- Valida Host exacto en las solicitudes GET del servicio para bloquear hosts externos y DNS rebinding.
- Restringe todos los GET de datos al origen del dashboard local.
- Restringe /api/health al dashboard local o al origen de la extensión.
- Elimina el backup por GET; ahora es POST y exige Host y origen del dashboard.

### Fixed
- El inicio oculto intenta py -3 y recurre a python si el lanzador no está disponible.
- Añade pruebas HTTP de aislamiento de origen, Host, acceso GET y backup POST.

### Notes
- No cambia el esquema SQLite, filtros, segmentación ni captura de telemetría.
- No se ejecutó contra la base real del usuario.

### Validation
- GitHub Actions en Windows: 14 pruebas aprobadas; manifest JSON, sincronización de versión y sintaxis de los cuatro archivos JavaScript aprobadas.
- La validación automatizada usa directorios temporales; no prueba todavía la instalación ni la captura en el juego del usuario.

## [Documentación de objetivos y arquitectura de análisis] — 2026-12-27

### Added
- `docs/APP-GOALS.txt`: objetivos normativos aprobados por el usuario; sus modificaciones requieren consentimiento explícito.
- Definición de tres escalas de análisis: microanálisis, macroanálisis y largo plazo.
- Reglas para medir estabilidad, derrape y control sin filtrar maniobras intencionales por inestabilidad.
- Definición de confianza exclusivamente predictiva, con pruebas independientes, consistencia, cobertura y validación posterior.
- Objetivos para mapa espacial, análisis de recorridos, optimizador de caja de cambios e interfaz minimalista con evidencia desplegable.

### Changed
- `docs/TUNING-LAB.md`: reemplaza la estabilidad de entrada como requisito por comparación condicionada a estado inicial y controles; distingue resultados observados, asociaciones, predicciones y validaciones.
- README: enlaza el documento normativo y resume las escalas y módulos objetivo.

### Status
- Documentación aprobada y registrada. No implica que los módulos descritos ya estén implementados o validados.

### Documentation follow-up
- Updated `docs/AI-HANDOFF.md` to require reading APP-GOALS first and preserve the approved decisions for future contributors and AIs.
- Updated `docs/LEARNING-AND-QUALITY.md` with response-based comparability, non-filtered intentional drift, three analysis scales and prediction-only confidence.
- Updated `docs/SPATIAL-ROADMAP.md` and `docs/ARCHITECTURE.md` to align map, route analysis and evidence semantics with the approved goals.
- Reorganized `ROADMAP.md` into dependencies and implementation stages. Pending features remain explicitly marked as not implemented.
- Documentation-only follow-up; no application code, local database or user data was modified.

- Precisó que una confianza del 50 % debe interpretarse como frecuencia esperada de acierto dentro de un rango/margen de predicción definido, y que debe calibrarse con predicciones previas y resultados posteriores no usados para entrenar. Mientras no haya calibración suficiente, la confianza debe marcarse como provisional.


## [Motor inicial de microanálisis] — 2026-12-27

### Added
- `application/service/analysis_engine.py`: partición de velocidad relativa, firmas de controles combinados, resúmenes observacionales y ventanas temporales con evolución de slip/velocidad y reversiones de dirección.
- Pruebas unitarias para intervalos, controles simultáneos, separación de episodios y retención de derrapes de ángulo/yaw elevados.

### Status
- Implementado como módulo puro y aislado; pendiente de ejecución CI.
- Aún no conectado a SQLite, API ni dashboard.
- No genera predicciones ni índice de confianza.
- No modifica la captura, los filtros existentes ni la base de datos local.


## [Integración inicial de microanálisis con SQLite y dashboard] — 2026-12-27

### Added
- Endpoint local `GET /api/interactions`, sujeto a las mismas validaciones de Host y origen del dashboard que el resto de datos privados.
- Consulta de muestras existentes sin modificar ni eliminar registros; limita la respuesta a las 25.000 muestras más recientes del vehículo, paquete mecánico y perfil actuales.
- Separación explícita de resultados por hash de configuración, velocidad relativa, combinación de controles, superficie y dispositivo.
- Vista «Interacciones» bajo demanda con resumen de grupos y ventanas temporales recientes.
- Bandas micro del 5% de la referencia y bandas amplias en tercios.

### Limitations
- La velocidad de referencia es la máxima observada en la base, no una velocidad máxima física verificada. Se muestra como provisional.
- La clasificación del control `steer` conserva el valor reportado por el feed; su escala/significado deben validarse en telemetría real.
- No se calculan predicciones, porcentajes de mejora ni confianza predictiva.
- La integración no requiere migraciones SQLite y no altera la instalación estable del usuario.

### Tests added
- SQLite integration test verifies that real stored samples produce interaction groups and temporal windows, that distinct configurations remain separated, and that high-slip observations remain present.
- API security test now includes `/api/interactions` among the dashboard-only endpoints.
