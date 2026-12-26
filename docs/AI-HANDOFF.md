# Guía para continuar el proyecto con otra IA

## Qué es el proyecto

NFSU2 Engineering analiza telemetría real de NFSU2 Online / Revived para aprender cómo se comporta cada vehículo y configuración. El objetivo final incluye trayectorias espaciales acumulativas, análisis de maniobras y recomendaciones de reglaje.

## Cómo empezar

1. Leer este archivo y el README.
2. Leer ROADMAP.md.
3. Leer toda la documentación de docs/.
4. Revisar el código y los commits más recientes antes de proponer cambios.
5. Confirmar cuál es la versión instalada por el usuario y compararla con VERSION.txt o el changelog.
6. No asumir que las notas históricas describen el código actual.

## Estado de recuperación

El repositorio fue creado el 26-12-2026 y recibió documentación inicial. El código ejecutable aún debe recuperarse e incorporarse. Las versiones locales mencionadas en conversaciones previas incluyen 0.6.4, 0.6.5 y referencias posteriores a una corrección 0.6.6; el ZIP 0.6.6 no está verificado en este repositorio. No declarar una versión como fuente oficial hasta inspeccionar el paquete.

## Entorno conocido

- Windows 11.
- Navegador Chromium/Brave.
- Python local para el servicio.
- Servicio local histórico en 127.0.0.1:8765.
- SQLite en %LOCALAPPDATA%\NFSU2Engineering\engineering.sqlite3.
- NFSU2 Online / Revived en nfsu2.xyz.
- U2 Mod Loader instalado y confirmado funcional por el usuario.

## Restricciones importantes

- El usuario juega con teclado, no volante/pedales.
- Las recomendaciones deben basarse en telemetría del juego y distinguir teoría de evidencia.
- No pedirle al usuario que inspeccione miles de líneas CSV manualmente; construir diagnósticos legibles.
- Dar pasos concretos y cortos para instalaciones y pruebas.
- No borrar ni recrear la base de datos.
- No cambiar filtros/umbrales por intuición.
- No confundir el ángulo de dirección con la trayectoria real durante un derrape.
- No afirmar que un widget, API o release está listo sin haberlo probado.

## Cómo colaborar

- Explicar el motivo de cada cambio técnico.
- Mantener un changelog por versión.
- Ejecutar pruebas de sintaxis y pruebas de integración pertinentes.
- Documentar campos, unidades y fuentes.
- Separar commits funcionales y cambios de documentación.
- Mantener los datos personales fuera del repositorio.
