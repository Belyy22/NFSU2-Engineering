# Roadmap

Este documento separa lo confirmado, lo pendiente y las decisiones que no deben adelantarse sin evidencia.

## Estado actual

- [x] Repositorio creado y conexión GitHub verificada.
- [x] Documentación base incorporada.
- [x] Recuperar e incorporar el código fuente de NFSU2 Engineering Local 0.6.6-alpha en `application/`.
- [x] Establecer `application/VERSION.txt` como versión canónica y sincronizar el manifest Chromium.
- [x] Añadir emparejamiento local y almacenamiento DPAPI del token del servicio.
- [x] Incorporar pruebas automatizadas iniciales y procedimiento de actualización.
- [ ] Validar la instalación con Chromium/Brave y telemetría real del juego.
- [ ] Establecer una etiqueta Git después de la validación local y aprobación del usuario.
- [ ] Integrar el acceso de telemetría espacial expuesto por U2 Mod Loader.
- [ ] Validar coordenadas, orientación y velocidad con datos reales.
- [ ] Construir el mapa de trayectorias y el comparador espacial.
- [ ] Implementar análisis de maniobras y recomendaciones trazables.

## Prioridad 0 — preservar el proyecto

1. Verificar los resultados de las pruebas locales y los cambios de migración.
2. Confirmar con el usuario la instalación en su PC; mantener su base SQLite intacta.
3. Mantener fuera del repositorio las bases de datos, exports personales y credenciales de instalación.
4. Crear una etiqueta de versión sólo después de validar el paquete y recibir autorización.

## Prioridad 1 — acceso espacial

La telemetría anterior no permitió confirmar coordenadas del vehículo. Se encontró race.position, que es una posición de clasificación, y los objetos gps.pos, mode.drone.pos y mode.skate.pos aparecieron en cero. No son coordenadas válidas del automóvil.

El usuario confirmó que U2 Mod Loader está instalado y funciona. Su API queda para una etapa posterior; los nombres que deben verificarse antes de integrarla incluyen:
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
