# NFSU2 Engineering

Suite de telemetría, análisis de dinámica vehicular y aprendizaje empírico para **NFSU2 Online / Revived**.

> Estado inicial: documentación y plan de recuperación del código. El código ejecutable todavía no está incorporado. No asumir que un ZIP o una versión mencionada en conversaciones anteriores está disponible hasta verificar su contenido.

## Objetivos

- Capturar telemetría de conducción en tiempo real.
- Asociar cada muestra con vehículo, configuración, superficie y contexto.
- Segmentar recorridos y maniobras sin descartar derrapes o trompos útiles.
- Aprender tendencias a partir de episodios comparables, evitando confundir correlación con causalidad.
- Reconstruir trayectorias espaciales usando posición y velocidad reales.
- Comparar recorridos por regiones físicas del mapa, incluso con trayectorias distintas.
- Producir recomendaciones de reglaje con evidencia, contexto y confianza.

## Documentación

- [Estado y hoja de ruta](ROADMAP.md)
- [Arquitectura prevista](docs/ARCHITECTURE.md)
- [Campos de telemetría conocidos](docs/FEED-FIELDS.md)
- [Segmentación, calidad y aprendizaje](docs/LEARNING-AND-QUALITY.md)
- [Mapa espacial y predicciones](docs/SPATIAL-ROADMAP.md)
- [Guía para continuar con otra IA](docs/AI-HANDOFF.md)
- [Historial de cambios](CHANGELOG.md)

## Privacidad

No subir bases SQLite, telemetría privada sin autorización, tokens, cookies, contraseñas, claves ni credenciales. El repositorio debe contener código, documentación, pruebas y ejemplos sintéticos o anonimizados.

## Estado técnico

La documentación refleja el conocimiento consolidado hasta el 26-12-2026. Los detalles marcados como pendientes de verificar no deben tratarse como implementados.
