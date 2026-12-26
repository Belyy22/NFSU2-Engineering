# Calidad, episodios y aprendizaje

## Principio central

Los datos de derrapes, trompos y pérdidas de control son valiosos. No deben descartarse sólo por tener yaw o slip altos. La calidad depende de si la muestra representa una observación utilizable para el análisis que se pretende hacer.

## Captura vs elegibilidad

La aplicación histórica guardaba muestras de conducción aunque luego fueran excluidas de perfiles. Esto permite conservar el contexto de contactos, impactos y recuperaciones.

No confundir:
- muestra capturada;
- muestra válida para aprendizaje;
- episodio suficientemente largo;
- episodio incluido en un perfil;
- comparación entre perfiles.

## Segmentación histórica

Valores de una rama anterior:
- captura cercana a 10 Hz;
- separación de episodios si el hueco supera 0,45 s;
- separación de sesiones alrededor de 20 s;
- episodio de aprendizaje requiere al menos 8 muestras válidas y 0,60 s de duración.

La segmentación puede dividir maniobras por cambios de actividad, dispositivo, superficie, cámara, mapa, pista, zona y otros contextos. Por eso, el contador de episodios cortos no equivale necesariamente al número de maniobras completas que el usuario realizó.

## Clasificación observada en una rama anterior

Actividades incluían aceleración, frenada, crucero, coast, giro, drift, spin, contacto, airborne, stopped e impacto.

Los umbrales exactos deben revisarse en el código recuperado antes de modificarlos.

## Impactos y contactos

Una versión previa separaba contacto leve de impacto fuerte y tenía recuperación postimpacto. La intención era:
- no invalidar derrapes por yaw/slip altos;
- excluir sólo muestras de contacto leve cuando correspondiera;
- reconocer impactos con señales corroboradas;
- conservar muestras de recuperación para reconstrucción;
- evitar bloqueos genéricos largos.

Los contadores de muestras excluidas no representan necesariamente eventos físicos únicos.

## Aprendizaje y comparaciones

Las comparaciones deben mantener contexto comparable:
- vehículo y paquete mecánico;
- perfil Dyno y reglaje;
- actividad y dispositivo de entrada;
- superficie, mapa, pista y zona;
- condición de carrera/humedad;
- bandas de velocidad y dirección.

Las comparaciones son observacionales. No demuestran que un slider haya causado un cambio. Para recomendaciones sólidas se necesita consistencia entre episodios, muestras suficientes y control de contexto.

## Diagnóstico pendiente

Antes de cambiar umbrales, conviene desglosar episodios candidatos por:
- actividad;
- cantidad de muestras (1–2, 3–4, 5–7, 8+);
- duración (<0,2; 0,2–0,4; 0,4–0,6; 0,6+ s);
- razón de cierre/split;
- razón de exclusión.

No ajustar el mínimo de 8 muestras o el gap de 0,45 s sin evidencia.
