# Roadmap

La dirección del producto está fijada en [docs/APP-GOALS.txt](docs/APP-GOALS.txt). Ese documento es normativo y solo puede modificarse con autorización explícita del usuario. Este roadmap organiza dependencias y estado de trabajo; no reemplaza los objetivos aprobados.

## Estado del producto

- [x] Repositorio y documentación base.
- [x] Recuperar e incorporar el código fuente de la aplicación local.
- [x] Establecer versión canónica y sincronización del manifest.
- [x] Añadir endurecimiento de acceso local, emparejamiento y pruebas automatizadas.
- [x] Incorporar banco inicial de configuración Default explícita e inmutable por vehículo/paquete/perfil en rama de desarrollo.
- [x] Aprobar y documentar objetivos de producto, tres escalas de análisis y confianza predictiva.
- [ ] Validar la instalación estable y conservar la base de datos real del usuario mediante backup antes de cualquier migración.
- [x] Implementar el canal de solo lectura U2 Mod Loader → puente local y persistencia espacial por muestra.
- [ ] Instalar el complemento en el U2 Mod Loader del usuario y validar posición, vector velocidad, orientación y sincronización en el juego.
- [ ] Completar y validar el microanálisis por interacción y bandas de velocidad.
  - [x] Crear primitivas para bandas relativas del 5%, controles combinados, ventanas temporales, evolución de slip/velocidad y correcciones de dirección.
  - [x] Consultar SQLite sin modificar registros y exponer un endpoint local protegido por el origen del dashboard.
  - [x] Mostrar grupos por configuración, contexto y respuesta en una vista bajo demanda.
  - [x] Enumerar automáticamente los vehículos históricos en Interacciones, con selección derivada de las identidades guardadas.
  - [x] Mantener paquetes/perfiles separados y calcular episodios independientes desde todas las muestras consultadas, no desde la ventana visible.
  - [x] Evitar que cambios de microintervalo o firma de controles fragmenten por sí solos una maniobra; registrar transiciones y marcar fragmentos cortos.
  - [ ] Sustituir la referencia provisional de velocidad máxima observada por una referencia física verificada.
  - [ ] Validar el comportamiento con telemetría real y ajustar la segmentación con evidencia.
- [ ] Implementar macroanálisis de maniobras.
- [ ] Construir mapa, trazadas y reproducción espacial.
- [ ] Implementar análisis de regiones, tramos, vueltas, carreras y paseos.
- [ ] Implementar comparaciones de rendimiento de largo plazo.
- [ ] Implementar optimizador de caja de cambios con límites reales del juego.
- [ ] Implementar modelos predictivos, calibración de confianza y recomendaciones.
- [ ] Simplificar la interfaz y dejar evidencia detallada disponible mediante «Ver más».

Los elementos marcados como pendientes no deben presentarse como funciones implementadas.

## Prioridad 0 — preservar el proyecto y los datos

1. Mantener `main` sin cambios hasta aprobación explícita.
2. Mantener la base SQLite original; hacer backup verificado antes de migraciones.
3. No versionar bases locales, telemetría privada, tokens, logs ni credenciales.
4. Toda migración debe ser aditiva cuando sea posible y tener pruebas de compatibilidad.
5. Distinguir pruebas automatizadas de validación real en Windows/Brave/juego.

## Prioridad 1 — banco de reglajes y contratos

La rama `feature/default-baseline-tuning-lab` contiene la base de Default explícito y documentación de referencia. El PR #1 continúa en draft.

- Default debe ser fábrica confirmada, no el primer reglaje detectado.
- Actual se compara contra Default.
- Toda propuesta se evalúa Default → Propuesta.
- La estabilidad es una magnitud medida, no un filtro de admisión.
- La confianza pertenece a la predicción y no representa la cantidad de muestras.
- No mostrar porcentajes de comportamiento sin modelo y evidencia validados.

## Prioridad 2 — integración espacial

La telemetría previa no confirmó coordenadas del vehículo. Los objetos de posición del feed que aparecieron en cero no son coordenadas válidas del automóvil.

El usuario confirmó que U2 Mod Loader está instalado y funciona. El complemento de integración ya usa las APIs documentadas:
- `game.carPos()` — posición del vehículo.
- `game.carVel()` — vector de velocidad.
- `game.carRows()` — matriz de orientación.
- `game.carForward()` — vector frontal del vehículo.

El campo `profile` identifica el reglaje Dyno activo; no debe usarse para inferir mapa, zona o actividad. La posición espacial se conserva separada del contexto de carrera.

Validar nombres, unidades, orden de ejes, coordenadas y sincronización temporal antes de usar los datos. Mantener separadas orientación y dirección real de movimiento.

## Prioridad 3 — tres escalas de análisis

1. **Microanálisis:** respuesta a acciones y combinaciones de controles, condicionada por estado inicial y bandas de velocidad.
2. **Macroanálisis:** secuencia de maniobras completas, incluyendo drift, transiciones y recuperación.
3. **Largo plazo:** curvas/regiones físicas, tramos, vueltas, carreras y paseos.

No exigir trayectorias ni resultados finales idénticos. La diferencia de velocidad, línea o ángulo puede ser un efecto del reglaje. La conducción natural es observacional; no afirmar causalidad sin pruebas controladas.

## Prioridad 4 — mapa y recorrido

- Guardar posición, vector de movimiento y orientación por muestra.
- Dibujar recorridos reales y nubes/bandas de trayectorias.
- Identificar regiones físicas, pendientes y elevación cuando estén disponibles.
- Relacionar maniobras locales con recorridos completos.
- Localizar contactos, impactos, recuperaciones y zonas de pérdida de control.
- Reproducir recorridos usando timestamps y velocidad registrados.

## Prioridad 5 — transmisión

Leer curvas de torque/potencia, RPM útiles, relaciones, relación final y límites de sliders. Permitir objetivo de velocidad final. Optimizar fuerza tractora y aceleración, respetando restricciones del juego y explicando compromisos.

## Prioridad 6 — predicción y confianza

La confianza indica cuánto respaldo tiene la predicción de que la reacción real se aproxime a la estimada. Considerar pruebas independientes, consistencia, dispersión, cobertura contextual, calidad de señales y validación posterior. Debe subir o bajar con evidencia nueva; no aumentar por frames correlacionados.

## Criterios de finalización

Una función no se considera terminada porque exista un control o una pantalla. Requiere:
- fuente y versión identificables;
- pruebas apropiadas;
- validación con telemetría real cuando corresponda;
- explicación de datos, límites e incertidumbre;
- trazabilidad hacia muestras y episodios originales;
- no alterar datos históricos sin migración justificada y backup.

Cualquier cambio a los objetivos de `docs/APP-GOALS.txt` requiere aprobación explícita del usuario.
