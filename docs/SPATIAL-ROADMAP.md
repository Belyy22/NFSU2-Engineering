# Mapa espacial, recorridos y predicciones

## Objetivo de producto

Construir un mapa acumulativo de recorridos reales del vehículo y permitir comparar cómo se comporta con diferentes configuraciones en las mismas regiones físicas.

No basta con dibujar una curva usando el volante. El vehículo puede apuntar hacia un lado mientras se desplaza lateralmente por deriva.

## Dos vectores distintos

- **Heading / orientación**: hacia dónde apunta el automóvil.
- **Velocity / movimiento**: hacia dónde se desplaza realmente.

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

- Mostrar el recorrido como una línea tenue.
- Acumular múltiples recorridos como nube/banda de trayectorias.
- Conservar pequeñas desviaciones; no forzar todas las líneas a una ruta ideal.
- Distinguir orientación del coche y dirección de movimiento.
- Reproducir el recorrido usando timestamps reales, no sólo una gráfica de velocidad.
- Permitir avanzar y retroceder por el recorrido con velocidad de reproducción configurable.
- Dibujar el vehículo con orientación real cuando la matriz de orientación esté validada.

## Comparación de regiones

No exigir que el usuario repita exactamente la misma curva. Primero se identifica la región física del mapa mediante coordenadas. Después se comparan segmentos que atraviesan esa región, agrupando por geometría local y contexto.

Las comparaciones deben poder considerar distinta velocidad, línea, vehículo/configuración, superficie y humedad, así como entrada, ápice, salida y recuperación.

No confundir una curva física con una pista completa.

## Maniobras y recorridos completos

Dos niveles complementarios:
1. **Episodios locales**: giro, frenada, aceleración, derrape, trompo, contacto, salto, aterrizaje y recuperación.
2. **Recorrido completo**: segmentar el trayecto en regiones/manobras y relacionarlas con los episodios locales.

Los recorridos completos aportan contexto; los episodios aportan detalle.

## Predicciones y recomendaciones

Sólo después de validar coordenadas y reunir datos suficientes:
- estimar tendencias de subviraje/sobreviraje;
- analizar estabilidad y facilidad de recuperación;
- recomendar más/menos deslizamiento o estabilidad;
- separar bandas de velocidad relativas al rango real del vehículo;
- explicar qué evidencia respalda cada recomendación.

Las salidas deben ser aproximaciones empíricas con confianza, tamaño de muestra y limitaciones. No presentar predicciones como simulación física exacta ni afirmar causalidad sin experimento adecuado.
