# Arquitectura del proyecto

## Propósito

NFSU2 Engineering es una herramienta local para observar el comportamiento real del vehículo en NFSU2 Online / Revived y aprender de recorridos repetidos. La prioridad es preservar datos y distinguir mediciones, inferencias e hipótesis.

## Arquitectura conocida de la aplicación local

La implementación previa descrita y probada por el usuario tenía estos componentes:

1. **Juego / página Revived**: expone feeds de telemetría.
2. **Extensión del navegador**: escucha feeds, compacta muestras y las envía al servicio local.
3. **Servicio Python local**: recibe lotes HTTP en 127.0.0.1:8765.
4. **SQLite local**: almacena muestras, recorridos, episodios, configuraciones y estadísticas.
5. **Dashboard web local**: consulta APIs del servicio y presenta recorridos, diagnóstico y aprendizaje.

Rutas y archivos históricos mencionados:
- extension/bridge.js
- extension/manifest.json
- extension/popup.html, popup.js, service-worker.js
- hud/nfsu-engine-hud.html (nombre exacto por verificar)
- service/server.py
- service/dashboard/app.js
- service/dashboard/index.html
- service/dashboard/style.css

La estructura exacta debe confirmarse al recuperar el código. Esta lista no autoriza a recrear archivos faltantes por intuición.

## Persistencia

La base local histórica se ubicaba en:

%LOCALAPPDATA%\NFSU2Engineering\engineering.sqlite3

La base es información local del usuario y **no debe versionarse en Git**.

Tablas conocidas en una rama anterior:
- drive_runs
- drive_samples
- tablas de episodios, configuraciones, perfiles y rutas (nombres y esquema completos por verificar).

Las migraciones deben ser aditivas cuando sea posible, con copia de seguridad previa y sin borrar sesiones.

## Flujo de datos esperado

Juego → puente de telemetría → servicio local → SQLite → API local → dashboard

Para datos espaciales, se prevé una segunda fuente complementaria:

U2 Mod Loader → módulo de lectura espacial → puente local → servicio

La integración debe ser de sólo lectura dentro del juego. No debe modificar física, memoria de juego ni controles.

## Separación de responsabilidades

- **Captura**: conservar muestras del feed, incluso cuando luego sean excluidas del aprendizaje.
- **Calidad**: marcar por qué una muestra no sirve para una estadística determinada.
- **Segmentación**: agrupar muestras en sesiones, recorridos y episodios.
- **Aprendizaje**: usar episodios comparables y evitar pseudo-replicación por muestras correlacionadas.
- **Visualización**: mostrar datos observados sin convertir gráficos en evidencia física no validada.
- **Recomendaciones**: expresar tendencias con incertidumbre y trazabilidad.

## Reglas de ingeniería

- No sobrescribir la base de datos al actualizar.
- No cambiar umbrales de segmentación sin analizar distribuciones y casos reales.
- No confundir velocidad longitudinal con velocidad total.
- No inferir coordenadas a partir de aceleración o ángulo de dirección.
- No afirmar causalidad a partir de comparaciones observacionales.
- Toda nueva propiedad de feed debe registrar ruta, tipo, unidad conocida/desconocida y validación.
