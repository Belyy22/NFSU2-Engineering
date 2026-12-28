# Banco de reglajes: referencia, análisis y simulación

## Decisión central

Cada combinación de vehículo, paquete mecánico (`build_hash`) y perfil Dyno tiene una configuración **Default** propia. Default representa los valores originales de fábrica y es una referencia inmutable para los análisis normales.

Nunca se debe inferir que la primera configuración observada es de fábrica. Una configuración solo puede guardarse como Default mediante una acción explícita del usuario después de restaurar el vehículo a sus valores originales. Una vez guardada, la aplicación no la sobrescribe automáticamente.

## Tres estados que no deben confundirse

- **Default:** snapshot de fábrica confirmado.
- **Actual:** configuración que el juego está usando ahora.
- **Propuesta:** configuración virtual que se está simulando.

El análisis del estado actual compara Default → Actual. Toda simulación compara Default → Propuesta, aunque la propuesta parta visualmente de los valores actuales. Cambiar Actual o una Propuesta nunca cambia Default.

La identidad de referencia incluye vehículo, paquete mecánico y perfil Dyno. No se debe reutilizar un Default entre paquetes o perfiles distintos.

## Principio de comparación: medir la respuesta, no exigir estabilidad

La estabilidad NO es una condición de admisión de datos ni un requisito para comparar interacciones. Es una propiedad que se mide. Un reglaje de drift puede buscar deslizamiento, yaw elevado y ángulos grandes; esos comportamientos son válidos y deben analizarse, no descartarse por ser inestables.

Las comparaciones deben condicionar las respuestas a las condiciones iniciales y a las órdenes del conductor, no exigir que la trayectoria o el resultado final sean iguales. La velocidad final, el ángulo final, la pérdida de velocidad, la trayectoria resultante y la recuperación pueden ser precisamente los efectos que se quieren comparar.

La aplicación debe distinguir:
- derrape elevado pero controlado;
- deslizamiento elevado con correcciones crecientes;
- pérdida de control probable o confirmada;
- maniobras intencionales de drift, giro o transición;
- recuperación después de una pérdida de control o contacto.

No clasificar un derrape como error solo por su ángulo. Evaluar evolución del ángulo de derrape, yaw, slip de ruedas, órdenes y correcciones del conductor, respuesta a esas correcciones y resultado posterior. Los umbrales y etiquetas deben validarse con telemetría real y no inferirse de un único indicador.

## Tres escalas de análisis

### 1. Microanálisis: respuesta inmediata

Analiza cómo responde el vehículo a una interacción concreta y a la secuencia temporal de controles. Considerar dirección ordenada, ángulo real de dirección, acelerador, freno, freno de mano, embrague, marcha, RPM, velocidad, yaw, aceleraciones, slip de neumáticos, suspensión, superficie y condiciones disponibles.

Las combinaciones de controles son importantes: girar acelerando, frenar girando, acelerar con embrague, frenar con embrague, freno motor, contravolante y transiciones. No reducirlas a variables independientes si la interacción combinada cambia la respuesta.

Separar siempre:
- orden del conductor (por ejemplo, entrada normalizada de dirección);
- ángulo físico/telemetría de dirección;
- respuesta de rotación del vehículo (yaw/yaw rate);
- dirección y velocidad reales de movimiento;
- ángulo de derrape entre orientación y vector de movimiento.

No comparar directamente grados de volante con grados de rotación del vehículo como si fueran la misma magnitud. Las métricas de respuesta deben considerar velocidad inicial, dispositivo de entrada, magnitud y velocidad de la orden, contexto y retardo temporal.

### 2. Macroanálisis: maniobra

Analiza secuencias completas como entrada, apoyo, apex, salida, frenada, aceleración, drift, transición, corrección y recuperación. Mide duración, velocidad de entrada y salida, velocidad conservada, trayectoria, ángulo de derrape, correcciones, pérdidas de adherencia y resultado.

### 3. Largo plazo: tramo y recorrido completo

Analiza una curva o región física del mapa, un tramo, una vuelta, una carrera o un paseo completo. Compara recorridos con trazadas diferentes sin exigir geometría idéntica. Considera región, sentido de circulación, elevación/pendiente si se puede medir, velocidad de entrada, controles, eventos, colisiones, tiempos y resultados.

Los tres niveles deben derivarse de los mismos registros originales y conservar enlaces a sus muestras, episodios, configuración y recorrido de origen.

## Velocidad y contexto

Usar bandas de velocidad relativas a una velocidad máxima de referencia del vehículo, divididas en categorías amplias (muy baja, baja, media, alta) y subintervalos más finos. La resolución puede ser adaptativa según cantidad y distribución de datos; no fijar intervalos de 50 km/h para todos los vehículos.

Guardar la velocidad máxima de referencia y la versión de la partición usada. Si cambia la referencia, no mezclar silenciosamente intervalos incompatibles.

Para comparar respuestas, condicionar por velocidad y estado al inicio de la interacción y por las órdenes de control. No exigir que la velocidad final coincida: su cambio es un resultado potencial del reglaje. Registrar por separado contexto inicial y evolución posterior.

## Estabilidad, deslizamiento y control

Estabilidad, derrape, adherencia, respuesta de giro y control son dimensiones distintas. No usar "estabilidad" como sinónimo de poco yaw o poco slip.

Medir, cuando existan señales válidas:
- ángulo de derrape y su evolución;
- yaw/yaw rate;
- slip longitudinal y lateral por rueda;
- aceleración lateral y longitudinal;
- dirección ordenada, ángulo real y correcciones;
- retardo y respuesta posterior a una corrección;
- velocidad y pérdida/conservación de velocidad;
- recuperación, trompo, contacto o colisión.

Los colores/alertas de intensidad (por ejemplo, verde a rojo) describen magnitud o riesgo de pérdida de control, no una valoración universal de calidad. Un ángulo o deslizamiento alto puede ser deseado en drift.

## Confianza de predicción (definición obligatoria)

El índice de confianza mostrado junto a una predicción mide exclusivamente **cuánta confianza merece la predicción de que el vehículo reaccionará como se estima con la configuración propuesta**. No mide estabilidad del vehículo, calidad general de la sesión, precisión de una lectura individual ni porcentaje de mejora.

Ejemplo: una predicción de `+8,4 % de respuesta de giro` con `50 % de confianza` significa que la estimación es +8,4 %, pero la evidencia disponible solo permite una confianza moderada/baja en que el resultado real se aproxime a esa estimación. No significa que el vehículo vaya a mejorar un 50 %.

Para que un valor como 50 % tenga significado probabilístico y no sea una etiqueta intuitiva, la predicción debe definir qué significa «acertar»: una métrica objetivo y un margen/rango de resultado aceptable, fijados antes de evaluar las pruebas. Por ejemplo, 50 % significa que, entre casos futuros suficientemente similares, se espera que aproximadamente la mitad caiga dentro del rango predicho. No significa que el efecto sea del 50 % ni que la magnitud estimada se reduzca a la mitad. La calibración debe comprobarse con predicciones anteriores y resultados posteriores que no se hayan usado para entrenar el modelo. Si todavía no hay suficientes predicciones históricas para calibrar esa probabilidad, la interfaz debe identificarla como confianza provisional/estimada, no como probabilidad empíricamente calibrada.

La confianza debe considerar:
- número de pruebas/episodios independientes relevantes;
- consistencia y dispersión de los resultados;
- cobertura de velocidades, maniobras y combinaciones de controles pertinentes;
- similitud entre el contexto de las pruebas y el contexto de aplicación de la predicción;
- calidad de las señales utilizadas y validez del modelo;
- incertidumbre e interacciones entre parámetros;
- validación de predicciones anteriores contra resultados observados.

No contar cada frame de un mismo episodio como prueba independiente. Más muestras correlacionadas no deben inflar artificialmente la confianza. La confianza puede aumentar o disminuir al entrar nueva evidencia. Si falta cobertura, el modelo no está validado o la propuesta queda fuera del dominio observado, mostrar confianza baja o «sin predicción fiable», no inventar un porcentaje.

La cantidad de muestras, episodios, sesiones, dispersión, rangos cubiertos y razones de confianza se consultan en «Ver más». Son evidencia explicativa, no el propio índice de confianza.

## Observación, asociación, predicción y validación

La aplicación debe etiquetar por separado:
1. **Observado:** lo que ocurrió realmente en los datos.
2. **Asociado al reglaje:** diferencia estadística observada entre configuraciones en contextos comparables.
3. **Predicho:** resultado estimado para una propuesta.
4. **Validado:** predicción contrastada con pruebas posteriores adecuadas.

La conducción natural es observacional: el conductor puede adaptar sus controles a cada reglaje. No atribuir automáticamente toda diferencia al vehículo. Las pruebas controladas con órdenes similares permiten inferencias más fuertes. No afirmar causalidad sin diseño y evidencia suficientes.

## Simulación

La simulación debe estimar el resultado de Default → Propuesta. No debe comparar con el último reglaje ni sumar cambios anteriores por accidente. Los parámetros que no cambian conservan su valor Default. Las interacciones entre parámetros deben contemplarse cuando haya evidencia; no asumir que los efectos individuales se suman linealmente.

La salida debe separar resultado estimado y confianza de esa predicción. Si no hay un modelo físico/empírico validado para un parámetro o combinación, mostrar «sin datos suficientes» en lugar de inventar un porcentaje.

## Recomendación rápida

El usuario selecciona un objetivo (por ejemplo, más estabilidad, más derrape, menos pérdida de tracción, mejor aceleración o recuperación). La recomendación muestra:
- parámetro(s) a cambiar y dirección/valor propuesto;
- efecto secundario relevante, brevemente;
- resultado estimado y confianza de la predicción.

El objetivo seleccionado puede darse por entendido; no hace falta repetirlo en texto largo.

## Caja de cambios

El optimizador de transmisión debe leer y conservar por vehículo los datos de caja y motor disponibles: relaciones, relación final, límites de sliders, curva de torque y potencia, RPM de torque/potencia máximos y corte. El usuario puede definir una velocidad final deseada.

Optimizar relaciones para mantener el motor en una zona útil y maximizar fuerza tractora/aceleración en ruedas, respetando los límites reales del juego. No buscar potencia idéntica en cada marcha. Mostrar caída de RPM al cambiar, velocidades por marcha, restricciones de sliders y compromisos. La velocidad teórica de una marcha no demuestra que el motor pueda alcanzarla: considerar potencia disponible y resistencia, o declarar qué parte no puede estimarse.

## Interfaz y conservación de evidencia

La vista principal debe ser minimalista y orientada a decisiones: configuración, métricas útiles, predicciones, confianza, recomendaciones, recorridos y mapas. Los registros detallados, distribuciones, muestras, episodios, definiciones y procedencia quedan detrás de «Ver más» o vistas de inspección.

La interfaz no debe exponer miles de registros como tarea principal del jugador. Sin embargo, los datos originales y sus vínculos deben conservarse y poder inspeccionarse. No eliminar registros válidos solo porque no sean necesarios en la vista principal.

## Estado de implementación

La primera etapa del banco añade almacenamiento explícito del Default por vehículo/paquete/perfil, evita sobrescrituras y prepara el banco virtual para usarlo como referencia. Todavía no implementa métricas porcentuales de comportamiento, modelo predictivo validado, recomendaciones rápidas, mapa completo ni optimizador de caja de cambios. Esas partes requieren etapas de captura, definición de métricas, validación y pruebas.



## Comparación inicial Default → Actual

La vista de reglajes muestra los parámetros normalizados que difieren del Default confirmado, agrupados por sistema y con ambos valores y su delta. Esta diferencia describe configuración, no mejora ni efecto dinámico. El banco virtual mantiene las propuestas separadas y no las aplica al juego. No se generan porcentajes de comportamiento hasta validar métricas y comparaciones de telemetría.


## Interfaz de aprendizaje: cobertura visible, diagnóstico bajo demanda

La pestaña Aprendizaje está orientada al usuario y muestra tarjetas por parámetro del vehículo/configuración seleccionados. Cada tarjeta presenta:
- cobertura de tramos de valores observados;
- estado de confianza de predicción, que permanece como «sin modelo validado» mientras no exista un modelo específico calibrado;
- detalle por clic con valores observados, tramos pendientes, episodios aptos y configuraciones que aportaron evidencia.

La cobertura inicial usa 25 tramos de referencia sobre la escala normalizada [-1, 1]. Se cuentan únicamente configuraciones que participaron en al menos un episodio válido (mínimo 8 muestras y 0,6 s). Es una medida descriptiva de cobertura, no una afirmación de que cada valor intermedio esté probado ni de que se conozca su efecto. Los puntos pendientes son representativos de esos tramos, no una lista de posiciones exactas obligatorias del juego.

No se publica un porcentaje de confianza derivado simplemente de muestras o episodios. La confianza debe depender de un modelo predictivo por parámetro y de validación contra resultados posteriores no utilizados para entrenar. Hasta entonces se muestra explícitamente que no hay modelo validado.

Los contadores de calidad y captura se conservan en un panel de desarrollador plegado y solo se consultan cuando el usuario lo solicita. La telemetría sigue capturándose de forma continua, pero la API de cobertura se consulta al abrir Aprendizaje o al pulsar actualizar. El informe analítico completo no debe formar parte del ciclo periódico del dashboard.

La carga de mapas también es bajo demanda: el endpoint /api/maps reconstruye información espacial a partir de registros y no debe ejecutarse cada cinco segundos. El usuario puede abrir Mapas y Zonas para solicitar esa vista, sin interrumpir la captura espacial.


## Convenciones de nombres, valores del feed y Default

La interfaz debe usar los nombres que aparecen en el juego, conservando además un nombre breve y comprensible. El nombre de juego es una etiqueta de presentación, no una prueba de que el valor numérico del feed use las mismas unidades. Los valores originales recibidos se conservan sin conversión destructiva.

En particular, los campos de altura delantera/trasera todavía no tienen una conversión verificada entre los valores guardados en `dyno.sliders` y los centímetros que muestra el juego. No asumir que un número como -0.15 o 0.92 representa metros o centímetros. Para resolverlo se debe capturar el mismo vehículo/perfil con varios puntos conocidos del slider y comparar el valor crudo del feed con el valor visible del juego; determinar si la relación es lineal, invertida, desplazada o no lineal; validar en valores intermedios y extremos antes de aplicar una función. Hasta entonces, mostrar el dato como valor reportado por el feed, sin unidad física inventada.

El botón «Cambiar Default» requiere una lectura reciente del juego y confirmación explícita. El Default anterior se archiva en `tuning_baseline_history` antes de reemplazarlo. Si no hay una lectura fresca de la configuración, el botón queda deshabilitado y el servicio rechaza una configuración obsoleta. El juego no siempre emite telemetría de vehículo dentro del Dyno; para guardar la referencia, salir al mundo, esperar una lectura nueva y comprobar que el vehículo/perfil detectado es el correcto.

## Requisitos futuros del optimizador de transmisión y nitro

La caja de cambios se optimiza automáticamente a partir de la relación final elegida por el usuario y los límites reales de sliders del juego. El usuario no debería tener que ajustar manualmente cada marcha. El resultado será una caja completa lista para copiar al juego; no se debe prometer escritura directa al juego mientras no exista una API comprobada que permita aplicarla.

El optimizador debe utilizar relaciones reales por marcha, relación final, RPM de corte, curva de torque/potencia, RPM de potencia máxima y límites de slider. Debe respetar los límites reales y no proponer combinaciones imposibles. El objetivo no es que todas las marchas tengan idéntica potencia, sino mantener el motor en la zona útil y maximizar la fuerza tractora/aceleración disponible sin sacrificar innecesariamente la velocidad final deseada.

Para cada transición debe informar la RPM después del cambio y la potencia disponible en dos escenarios de cambio: (a) justo antes de la zona roja/corte operativo y (b) a 100 RPM por debajo del corte. Expresar la potencia como porcentaje de la potencia máxima medida en la curva del motor, y aclarar si el valor es potencia del motor o potencia estimada en rueda. No confundir el porcentaje de potencia en el punto de cambio con la fuerza tractora de la marcha siguiente.

El nitro tendrá un único panel de análisis de trade-off tiempo ↔ potencia. La calibración es corta (aproximadamente diez puntos de muestra); el panel debe resumir duración, aporte de potencia/torque y compromiso, sin multiplicar pestañas o controles innecesarios.


## Paneles de aprendizaje y lectura del Dyno en vivo

- El detalle de un parámetro se expande dentro de su propia tarjeta, no en un panel separado al final de la pestaña. La expansión muestra juntos cobertura, tramos observados/pendientes, episodios y configuraciones, con transición suave y respetando `prefers-reduced-motion`.
- El HUD Smart Shift v4.3.0 escucha `api.on('car-info')` de forma independiente del feed `car`. El puente local también recibe `car-info`, pero antes sólo intentaba enviarlo mediante `flush()`, que abortaba cuando no había muestras de conducción. En el Dyno `queueSample` descarta correctamente los frames fuera del mundo, por lo que la configuración quedaba en memoria y nunca llegaba al servidor.
- La solución separa configuración en vivo de telemetría de conducción: el puente envía lotes `carInfo` incluso con `samples=[]`; SQLite conserva la última configuración en `live_car_info`; `/api/current` prioriza el último estado recibido hasta que llegue una configuración posterior, sin crear sesiones, episodios ni muestras ficticias.
- El botón Cambiar Default puede validar el origen con la marca temporal de `live_car_info` o de la última muestra de conducción. Los datos del Dyno sirven para leer y guardar configuración; no deben alimentar análisis de maniobras, aprendizaje de conducción ni mapas.
- Prueba obligatoria: cambiar final drive y relaciones desde el Dyno con el coche fuera del mundo, confirmar que `/api/current` cambia de configuración y que el contador de muestras/sesiones no aumenta.
