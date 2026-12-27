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

## Dependencias y validación

La API espacial de U2 Mod Loader debe validarse antes de usar datos: nombres de campos, unidades, orden de ejes, sistema de coordenadas, orientación y sincronización temporal. No inventar posiciones a partir de aceleración, yaw o ángulo de dirección.
