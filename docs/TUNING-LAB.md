# Banco de reglajes: referencia, análisis y simulación

## Decisión central

Cada combinación de vehículo, paquete mecánico (`build_hash`) y perfil Dyno tiene una configuración **Default** propia. El Default representa los valores originales de fábrica y es una referencia inmutable para los análisis normales.

Nunca se debe inferir que la primera configuración observada es de fábrica. Una configuración solo puede guardarse como Default mediante una acción explícita del usuario después de restaurar el vehículo a sus valores originales. Una vez guardada, la aplicación no la sobrescribe automáticamente.

## Tres estados que no deben confundirse

- **Default:** snapshot de fábrica confirmado.
- **Actual:** configuración que el juego está usando ahora.
- **Propuesta:** configuración virtual que se está simulando.

El análisis del estado actual compara Default → Actual. Toda simulación compara Default → Propuesta, aunque la propuesta parta visualmente de los valores actuales. Cambiar Actual o una Propuesta nunca cambia Default.

La identidad de referencia incluye vehículo, paquete mecánico y perfil Dyno. No se debe reutilizar un Default entre paquetes o perfiles distintos.

## Presentación

La vista normal debe ser minimalista. Mostrar únicamente métricas y diferencias numéricas breves, por ejemplo:

- `+X %` estabilidad
- `+X %` respuesta de giro
- `-X %` deslizamiento
- nivel de confianza

No mostrar métricas que no puedan calcularse con datos válidos. No convertir la diferencia de un slider en un porcentaje de comportamiento. Los detalles físicos, definiciones, evidencia y limitaciones van detrás de un control desplegable.

## Origen de las métricas

Los porcentajes de comportamiento se calculan desde episodios reales comparables entre Default y Actual/Propuesta. Las comparaciones deben emparejar, como mínimo, vehículo y paquete, perfil, actividad/fase, superficie, mapa/zona/track, humedad, bandas de velocidad y dirección, y dispositivo de entrada cuando esos campos estén disponibles.

Las métricas deben tener definiciones operativas explícitas. Ejemplos candidatos:
- Respuesta de giro: yaw por grado de dirección, en contextos comparables.
- Deslizamiento: slip angle y/o slip lateral de los ejes, según maniobra.
- Estabilidad: variabilidad y recuperación de la respuesta entre episodios repetidos; no equivale a simplemente tener menos yaw.
- Aceleración: cambio de velocidad bajo condiciones comparables, sin mezclar marchas, velocidades iniciales ni nitro.

Un resultado sin suficientes episodios comparables se muestra como no disponible. La confianza debe reflejar principalmente número de episodios independientes, dispersión, cobertura de contextos y consistencia del efecto. No se deben contar muestras correlacionadas del mismo episodio como pruebas independientes.

## Simulación

La simulación debe estimar el resultado de Default → Propuesta. No debe comparar con el último reglaje ni sumar cambios anteriores por accidente. Los parámetros que no cambian conservan su valor Default. Las interacciones entre parámetros deben contemplarse cuando haya evidencia; no asumir que los efectos individuales se suman linealmente.

La salida debe distinguir estimación de observación real. Si no hay un modelo físico/empírico validado para un parámetro o combinación, mostrar «sin datos suficientes» en lugar de inventar un porcentaje.

## Recomendación rápida

El usuario selecciona un objetivo (por ejemplo, más estabilidad, más derrape, menos pérdida de tracción, mejor aceleración o recuperación). La recomendación debe mostrar:
- parámetro(s) a cambiar y dirección/valor propuesto;
- efecto secundario relevante, en una frase breve;
- confianza.

El comportamiento objetivo puede darse por entendido a partir de la opción seleccionada; no hace falta repetirlo en texto largo. Las recomendaciones deben basarse en el modelo y la evidencia disponible, y nunca presentarse con confianza alta si la evidencia no lo permite.

## Estado de implementación

La primera etapa añade almacenamiento explícito del Default por vehículo/paquete/perfil, evita sobrescrituras y prepara el banco virtual para usarlo como referencia. Todavía no implementa métricas porcentuales de comportamiento, simulación validada ni recomendaciones rápidas. Esas partes requieren primero definir y validar las métricas con datos de conducción comparables.
