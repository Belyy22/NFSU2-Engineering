# Calidad, episodios y aprendizaje

## Principio central

La calidad de una muestra depende de la pregunta analítica, no de si el vehículo se comportó de forma estable. Derrapes, trompos, transiciones agresivas y pérdidas de control pueden contener información valiosa. La estabilidad, el derrape, el deslizamiento y la capacidad de recuperación son variables que se miden, no filtros universales.

## Captura vs elegibilidad

No confundir:
- muestra capturada;
- muestra válida para una métrica concreta;
- interacción/episodio segmentado;
- maniobra completa;
- recorrido completo;
- prueba independiente;
- comparación entre configuraciones.

Conservar las muestras originales y marcar elegibilidad por análisis, junto con contexto y motivo de exclusión específico. Un impacto puede contaminar el modelo de respuesta normal, pero su localización y la recuperación posterior siguen siendo información útil.

## Escalas de análisis

1. **Microanálisis:** respuesta inmediata a una acción o combinación de controles, con secuencia temporal.
2. **Macroanálisis:** maniobra completa, como entrada/apex/salida, drift/transición/recuperación o frenada/aceleración.
3. **Largo plazo:** región física, tramo, vuelta, carrera, paseo o recorrido completo.

Las tres escalas deben derivarse de muestras originales enlazadas. No reemplazar el detalle por promedios desconectados.

## Comparabilidad

Comparar respuestas bajo condiciones iniciales y órdenes pertinentes; no exigir que la trayectoria o el resultado final sean iguales. Condiciones útiles pueden incluir:
- vehículo, paquete mecánico y perfil Dyno;
- estado inicial y banda de velocidad;
- órdenes de dirección, acelerador, freno, freno de mano y embrague;
- dispositivo de entrada;
- marcha/RPM cuando sean relevantes;
- superficie, humedad, mapa/región y sentido de circulación;
- fase de maniobra y contexto.

La velocidad final, trayectoria resultante, ángulo de derrape y pérdida/conservación de velocidad son resultados potenciales, no requisitos de emparejamiento.

No comparar grados de dirección con grados de yaw como si fueran la misma magnitud. Separar orden normalizada, ángulo real de dirección, orientación, vector de movimiento y ángulo de derrape. Validar unidades y convenciones antes de calcular ganancias o retardos.

## Control, derrape y estabilidad

Evaluar la evolución del comportamiento y su relación con las órdenes del conductor:
- magnitud y evolución del ángulo de derrape;
- yaw/yaw rate y aceleraciones;
- slip longitudinal/lateral por rueda;
- dirección ordenada y correcciones;
- respuesta y retardo después de corregir;
- conservación/pérdida de velocidad;
- recuperación, trompo, contacto o colisión.

Un ángulo grande no significa por sí mismo pérdida de control. Una maniobra intencional de drift puede tener alta intensidad y seguir siendo válida. Clasificar control/pérdida usando señales combinadas, evolución y contexto, no un umbral aislado.

## Confianza de predicción

El índice de confianza de la interfaz mide exclusivamente la fiabilidad de una predicción de respuesta. No mide la calidad general de los registros, la estabilidad, ni la cantidad bruta de frames.

Considerar episodios/pruebas independientes pertinentes, consistencia, dispersión, cobertura de velocidad y maniobras, contexto de aplicación, calidad de señales, incertidumbre del modelo e historial de predicciones contrastadas con resultados reales. No contar frames correlacionados de un episodio como pruebas independientes. La confianza puede subir o bajar. Los detalles y estadísticas se muestran detrás de «Ver más».

## Observación y causalidad

La conducción natural es observacional: el conductor adapta sus controles a cada reglaje. Diferencias observadas pueden estar influidas por esa adaptación. Separar:
- respuesta observada;
- diferencia asociada a la configuración;
- predicción para una propuesta;
- efecto validado mediante pruebas posteriores adecuadas.

No afirmar causalidad sin pruebas controladas suficientes.

## Segmentación histórica

Valores de una rama anterior:
- captura cercana a 10 Hz;
- separación de episodios si el hueco supera 0,45 s;
- separación de sesiones alrededor de 20 s;
- episodio de aprendizaje requiere al menos 8 muestras válidas y 0,60 s de duración.

Son valores históricos, no verdades universales. La segmentación puede dividir maniobras por cambios de actividad, dispositivo, superficie, cámara, mapa, pista, zona y otros contextos. El contador de episodios cortos no equivale necesariamente al número de maniobras completas.

No modificar umbrales sin diagnóstico de distribuciones y casos reales.

## Impactos y contactos

- Conservar muestras de contacto e impacto.
- Excluir del modelo normal solo las muestras que estén contaminadas para esa pregunta.
- Mantener eventos de impacto y recuperación como categorías analizables por separado.
- No descartar automáticamente todo un recorrido después de un contacto.
- Evitar bloqueos genéricos largos que oculten comportamiento posterior.

## Diagnóstico previo a cambios

Antes de modificar segmentación o calidad, desglosar candidatos por actividad, cantidad de muestras, duración, razón de cierre/split y razón de exclusión. Validar con ejemplos reales y pruebas automatizadas.
