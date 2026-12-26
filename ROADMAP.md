# Roadmap

Este documento separa lo confirmado, lo pendiente y las decisiones que no deben adelantarse sin evidencia.

## Estado actual

- [x] Repositorio creado y conexión GitHub verificada.
- [x] Documentación base incorporada.
- [ ] Recuperar e incorporar el código fuente ejecutable de la versión local realmente instalada.
- [ ] Establecer una versión base reproducible y una etiqueta Git.
- [ ] Incorporar pruebas automáticas mínimas y procedimiento de actualización.
- [ ] Integrar el acceso de telemetría espacial expuesto por U2 Mod Loader.
- [ ] Validar coordenadas, orientación y velocidad con datos reales.
- [ ] Construir el mapa de trayectorias y el comparador espacial.
- [ ] Implementar análisis de maniobras y recomendaciones trazables.

## Prioridad 0 — preservar el proyecto

1. Recuperar el paquete fuente más reciente y verificar su estructura.
2. Revisar diferencias entre código, número de versión y textos de interfaz.
3. Excluir bases de datos, exports personales y secretos.
4. Incorporar el código en carpetas claras, con instrucciones para instalar y actualizar.
5. Crear una etiqueta de versión sólo después de validar el paquete.

## Prioridad 1 — acceso espacial

La telemetría anterior no permitió confirmar coordenadas del vehículo. Se encontró race.position, que es una posición de clasificación, y los objetos gps.pos, mode.drone.pos y mode.skate.pos aparecieron en cero. No son coordenadas válidas del automóvil.

El usuario confirmó que U2 Mod Loader está instalado y funciona. La API que debe verificarse en su documentación/código antes de integrarla incluye:
- game.carPos() — posición del vehículo.
- game.carVel() — vector de velocidad.
- game.carRows() y/o game.carForward() — orientación del vehículo.

No asumir nombres, unidades, orden de ejes ni espacio de coordenadas hasta validar valores en movimiento y en reposo.

## Prioridad 2 — reconstrucción de recorridos

- Guardar posición mundial y tiempo de cada muestra.
- Mantener por separado orientación del coche y vector real de movimiento.
- Dibujar trayectorias reales y una nube/banda acumulada de recorridos.
- Identificar regiones físicas del mapa, no sólo nombre de pista o ángulo de dirección.
- Reproducir el movimiento respetando timestamps y velocidad.
- Inspeccionar colisiones, contactos, saltos y pérdidas de control sin detener la captura.

## Prioridad 3 — análisis y aprendizaje

- Diagnóstico por maniobra: entrada, apoyo, transición, salida, derrape, recuperación, frenada, aceleración, contacto y aterrizaje.
- Comparación de segmentos de una misma región, aun con velocidades o líneas distintas.
- Separar comportamiento observado de hipótesis sobre causas.
- Aprender efectos asociados a configuraciones reales del juego.
- Recomendar estabilidad, más o menos deslizamiento y control por bandas de velocidad.
- Mostrar evidencia, cantidad de episodios y confianza; no inventar porcentajes ni causalidad.

## Criterios de finalización

Una función no se considera terminada sólo porque la interfaz la muestre. Debe tener fuente y versión identificables, pruebas apropiadas, validación con telemetría real, explicación de sus datos y limitaciones, y no alterar datos históricos sin migración justificada.
