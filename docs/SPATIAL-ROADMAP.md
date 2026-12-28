# Mapa espacial, recorridos y predicciones

## Objetivo de producto

Construir un mapa acumulativo de recorridos reales del vehículo y permitir comparar cómo se comporta con diferentes configuraciones en las mismas regiones físicas. El mapa debe ser una herramienta de análisis, no una ilustración.

No basta con dibujar una curva usando el volante. El vehículo puede apuntar hacia un lado mientras se desplaza lateralmente por deriva.

## Dos vectores distintos

- **Heading / orientación:** hacia dónde apunta el automóvil.
- **Velocity / movimiento:** hacia dónde se desplaza realmente.

La diferencia angular entre ambos permite estimar el ángulo de deriva en el plano horizontal, siempre que ejes y convenciones estén validados.

## Datos necesarios

Por muestra, idealmente:
- timestamp de juego y timestamp local;
- posición mundial XYZ;
- vector velocidad XYZ;
- orientación (matriz/basis o forward vector);
- yaw rate y aceleración;
- velocidad escalar del feed como control cruzado;
- vehículo, configuración, superficie, humedad y contexto;
- flags de calidad, contacto, impacto, airborne y recuperación.

## Visualización de trayectoria

- Mostrar recorridos y acumular múltiples recorridos como nube/banda de trayectorias.
- Conservar desviaciones reales; no forzar todas las líneas a una ruta ideal.
- Distinguir orientación del coche y dirección de movimiento.
- Reproducir el recorrido usando timestamps y velocidad reales, no solo una gráfica de velocidad.
- Permitir avanzar y retroceder por el recorrido con velocidad de reproducción configurable.
- Dibujar el vehículo con orientación real cuando la matriz esté validada.
- Localizar impactos, contactos, derrapes, pérdidas de control y recuperaciones sobre el recorrido inspeccionado.

## Comparación de regiones y recorridos

No exigir que el usuario repita exactamente la misma curva. Identificar la región física mediante coordenadas y comparar segmentos que atraviesan esa región. Considerar dirección de circulación, geometría local, velocidad inicial, controles, superficie, humedad, reglaje y fase de maniobra.

No exigir que la velocidad final o la trayectoria coincidan: pueden ser resultados del reglaje. Conservar las diferencias de línea y velocidad como parte de la evaluación.

Distinguir niveles:
1. microanálisis de respuestas locales;
2. macroanálisis de maniobras dentro de la región;
3. largo plazo del tramo, vuelta, carrera o paseo completo.

Los recorridos completos aportan contexto; las maniobras aportan evolución; las microlecturas aportan respuesta inmediata.

## Contexto del terreno y sesiones

Reconocer curvas, intersecciones, pendientes y desniveles solo cuando la geometría espacial y elevación lo permitan. Etiquetar sesiones como carrera, paseo, prueba u otra actividad usando señales explícitas del juego cuando existan; si se infiere, indicar incertidumbre y permitir corrección manual.

## Predicciones y recomendaciones

Solo después de validar coordenadas, reunir evidencia y validar los modelos:
- estimar tendencias de giro, deslizamiento, adherencia y recuperación;
- evaluar respuestas por bandas de velocidad relativas al vehículo;
- comparar resultados por región y recorrido;
- explicar qué evidencia respalda cada resultado.

El índice de confianza mostrado junto a una predicción mide exclusivamente la fiabilidad de esa predicción, no la estabilidad del vehículo ni la calidad global de la sesión. Debe considerar pruebas independientes, consistencia, dispersión, cobertura contextual, calidad de señales e historial de validación. Puede subir o bajar. La cantidad de muestras y episodios se presenta como evidencia adicional detrás de «Ver más».

No presentar predicciones como simulación física exacta ni afirmar causalidad sin experimento adecuado.

## Fuente U2 Mod Loader: integración inicial

El complemento `application/integrations/u2-modloader/nfsu2-engineering-spatial.js` registra un mod de solo lectura mediante `U2ML.register`. Publica instantáneas con:
- posición mundial `game.carPos()`, en metros;
- vector de velocidad `game.carVel()`, en m/s;
- orientación `game.carRows()` y vector frontal `game.carForward()`;
- estado de mundo/conducción, flujo, estado de carrera y origen del frame.

El puente de Engineering recibe esas instantáneas mediante `window.postMessage`, las empareja con la muestra Revived temporalmente más cercana (máximo 250 ms) y guarda la procedencia y edad de la asociación. El servidor persiste el objeto espacial en cada muestra y en `drive_samples`. Las coordenadas se describen como metros en el mundo con Z hacia arriba, según la API documentada del Mod Loader.

El campo `profile` sigue representando el reglaje Dyno activo (por ejemplo, Drift o Circuit). No identifica mapa, zona ni tipo de actividad. Mapa/zona y tipo de carrera continúan siendo campos independientes del feed; las coordenadas permitirán construir una referencia espacial cuando se validen con recorridos reales.

**Estado:** código inicial implementado; requiere instalar el complemento en U2 Mod Loader y validar en el juego que las posiciones cambian coherentemente, que velocidad y orientación coinciden con el vehículo y que la asociación temporal se mantiene dentro del margen. Hasta entonces, las coordenadas son datos observados en bruto, no un mapa validado.

## Implementación de la primera visualización espacial

- La identidad de una tarjeta de mapa se agrupa por mapa + track. El campo area/district se conserva como lista de zonas descriptivas; no debe generar una tarjeta separada.
- Las estadísticas cuentan episodios y sesiones distintas, no filas multiplicadas por un JOIN.
- El reproductor de recorridos extrae `u2ml.position_m`, `velocity_mps` y `forward` desde el JSON espacial asociado a cada muestra.
- La primera trayectoria se dibuja en el plano XY mundial, en metros, manteniendo la misma escala en ambos ejes. Z se conserva y se muestra como elevación dentro de XYZ.
- El marcador interpola su posición XYZ entre las dos muestras que encierran el instante reproducido, usando `recorded_at`; no avanza a una velocidad visual fija por muestra.
- El vector frontal y el vector velocidad se interpolan en el mismo instante, manteniendo la orientación del coche separada de la dirección real de movimiento.
- Los valores instantáneos del feed se interpolan para que el panel de telemetría corresponda al instante del marcador. La geometría de la ruta sigue usando solo posiciones observadas; la interpolación no persiste datos ni inventa una trayectoria.
- Si faltan dos o más posiciones válidas, la interfaz informa que no hay geometría suficiente; nunca dibuja una ruta sintética.
- La pestaña Mapas y zonas agrupa también recorridos libres desde `drive_runs`/`drive_samples`, aunque no exista una carrera ni una ruta declarada por Revived.
- Las tarjetas priorizan trazas XY reales de U2 Mod Loader cuando hay al menos dos posiciones; la ruta declarada por Revived queda como referencia cuando todavía no hay una traza observada.
- Los mapas agrupan por mapa + pista y reúnen zonas como subdivisiones. El preview de mapa es una vista acumulada; los datos de cada recorrido siguen conservados a resolución completa en su registro independiente.

## Dependencias y validación

La API espacial de U2 Mod Loader debe validarse antes de usar datos para predicciones: nombres de campos, unidades, orden de ejes, sistema de coordenadas, orientación y sincronización temporal. No inventar posiciones a partir de aceleración, yaw o ángulo de dirección. La primera vista XY es una inspección de coordenadas observadas, no todavía un mapa topológico validado ni una comparación de reglajes.


## Capa acumulativa de superficies detectadas por las ruedas

- La extensión conserva las listas originales `wheels.surface` y `wheels.ground`. El servidor las persiste por muestra sin reducirlas a la primera rueda.
- La clasificación general `surface` da prioridad a carretera/asfalto cuando cualquiera de las ruedas detecta ese tipo; el detalle completo permanece guardado.
- Mapas y zonas acumula lecturas en celdas espaciales de 2 m vinculadas a la posición mundial U2 Mod Loader. Una nueva pasada actualiza la celda visitada y suma evidencia; las celdas no recorridas permanecen intactas.
- Si una celda contiene carretera y otras superficies, carretera prevalece en el color principal, sin descartar conteos secundarios.
- La intensidad del color usa una referencia relativa de altura Z del origen del vehículo para atenuar visualmente zonas más bajas. **No es una medición directa de altura del suelo ni de cada contacto de neumático**.
- Las celdas representan la posición mundial del vehículo asociada a las lecturas de ruedas. No se dibujan cuatro huellas individuales hasta validar el orden físico de los arrays y los offsets de cada rueda.
- Migración aditiva: los registros históricos reciben listas vacías por defecto; no se reescriben ni eliminan.


## Visualización de recorridos y mapas

- Las tarjetas de mapas tienen un control individual para ampliar/reducir su vista.
- La capa de superficies elimina los bordes oscuros, aumenta el radio de dibujo y aplica un desenfoque gaussiano leve para suavizar la unión de muestras cercanas sin perder las diferencias de materiales.
- La reproducción de recorridos marca con una X roja las posiciones XYZ de muestras clasificadas como impacto fuerte por los criterios existentes. La marca solo aparece en Recorridos; giros bruscos intencionales no son impactos por sí solos.
- El servicio guarda una bandera de impacto por muestra mediante migración aditiva. Los registros históricos reciben 0 y no se reinterpretan retroactivamente.
