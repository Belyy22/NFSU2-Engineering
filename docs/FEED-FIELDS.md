# Telemetría: campos conocidos

Este documento recoge campos observados en los feeds de Revived. Los nombres y semánticas deben confirmarse contra el código actual antes de implementar cambios.

## Feed del vehículo (car)

Campos observados:
- speed, speedFwd: velocidad en m/s.
- rpm, rpmIdle, rpmRedline, rpmMax.
- gear.
- throttle, brake, handbrake, clutch, engineLoad.
- steer: dirección normalizada aproximadamente entre -1 y 1.
- steerAngle: radianes.
- slipAngle: radianes.
- accel=[forward,left,up]: m/s², sin gravedad.
- angVel=[roll,pitch,yaw]: rad/s.
- yaw, pitch, roll.
- airborne.
- rain, wet, cover.
- drift, race, map, track, district, area, camera.
- input, events, wheels.

Conversión usada en el análisis anterior:
- km/h = m/s × 3.6.
- grados/s = rad/s × 180/π.
- G = aceleración en m/s² ÷ 9.80665, recordando que el feed de aceleración no incluye gravedad.

## Feed de ruedas

Campos observados:
- surface, ground.
- slipLong, slipLat: m/s; no son porcentajes ni ángulos.
- grip.
- suspension: recorrido/compresión reportada en metros; no es altura del vehículo.
- spin.
- brakeTemp.
- brakeTorque.

No asumir que grip equivale al ajuste del neumático o que suspension representa la altura estática.

## Feed de configuración / vehículo

El evento car-info observado llega asociado al vehículo y puede incluir:
- perfiles Dyno: circuit, drag, drift, streetx;
- sliders normalizados entre -1 y 1;
- relaciones de caja;
- curva de torque con 9 puntos.

Debe verificarse la estructura exacta al recuperar la fuente y capturar ejemplos.

## Feed espacial: diagnóstico anterior

Un diagnóstico automático inspeccionó hasta 100 campos distintos durante 1.463 muestras. Hallazgos:
- race.position estaba presente, pero es posición en clasificación, no coordenada.
- gps.pos=[0,0].
- mode.drone.pos=[0,0,0].
- mode.skate.pos=[0,0,0].
- accel y angVel son datos dinámicos útiles, pero no localizan al vehículo.
- distance apareció con valores crecientes, pero su significado espacial no está confirmado.

Conclusión: ese feed, en esa prueba, no proporcionó coordenadas mundiales utilizables del automóvil.

## API espacial de U2 Mod Loader — pendiente de validación

El usuario instaló U2 Mod Loader y confirmó que la extensión funciona. La API señalada para investigación es:
- game.carPos()
- game.carVel()
- game.carRows()
- game.carForward()

Antes de usarla:
1. Leer la implementación/documentación actual del mod loader.
2. Confirmar contexto de ejecución y disponibilidad de game.
3. Registrar muestras en reposo y movimiento.
4. Confirmar ejes, unidades, orientación, handedness y sistema de coordenadas.
5. Verificar que la velocidad vectorial coincide razonablemente con cambios de posición.
6. Comprobar el ángulo entre heading y vector de velocidad para distinguir orientación de deriva.

No tratar estos nombres como contrato estable hasta completar esa validación.
