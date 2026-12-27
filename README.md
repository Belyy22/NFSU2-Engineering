# NFSU2 Engineering

Suite de telemetría, análisis de dinámica vehicular y aprendizaje empírico para **NFSU2 Online / Revived**.

La aplicación local recuperada desde el paquete **0.6.6-alpha** está en [`application/`](application/). Esta versión reúne una extensión Chromium, un servicio local Python, almacenamiento SQLite y un dashboard web.

## Objetivos

- Capturar telemetría de conducción en tiempo real.
- Asociar cada muestra con vehículo, configuración, superficie y contexto.
- Segmentar recorridos y maniobras sin descartar derrapes o trompos útiles.
- Aprender tendencias a partir de episodios comparables, evitando confundir correlación con causalidad.
- Reconstruir trayectorias espaciales usando posición y velocidad reales.
- Comparar recorridos por regiones físicas del mapa, incluso con trayectorias distintas.
- Producir recomendaciones de reglaje con evidencia, contexto y confianza.

## Aplicación local

- [Instrucciones de instalación y actualización](application/LEEME_PRIMERO.txt)
- [Funciones y notas de la versión importada](application/README.md)
- [Versión canónica de la aplicación](application/VERSION.txt)

El servicio se enlaza únicamente a `127.0.0.1:8765` y usa la base local `%LOCALAPPDATA%\NFSU2Engineering\engineering.sqlite3`. La extensión y el servicio se emparejan mediante un código temporal de un solo uso. Windows protege el token persistente del servicio con DPAPI para el usuario actual; el token de la extensión queda en `chrome.storage.local` del perfil del navegador. La base, los tokens y la telemetría no forman parte del repositorio.

La identidad de desarrollo de la extensión se fija con la clave **pública** del `manifest.json`. La clave privada correspondiente no se conserva en el repositorio ni se necesita para cargar la extensión desempaquetada. Para publicar un CRX o usar Chrome Web Store se necesitará gestionar de forma segura una clave privada compatible; esta copia pública no habilita por sí sola la publicación firmada.

## Documentación

- [Estado y hoja de ruta](ROADMAP.md)
- [Arquitectura prevista](docs/ARCHITECTURE.md)
- [Campos de telemetría conocidos](docs/FEED-FIELDS.md)
- [Segmentación, calidad y aprendizaje](docs/LEARNING-AND-QUALITY.md)
- [Mapa espacial y predicciones](docs/SPATIAL-ROADMAP.md)
- [Contrato del banco de reglajes y simulación](docs/TUNING-LAB.md)
- [Guía para continuar con otra IA](docs/AI-HANDOFF.md)
- [Historial de cambios](CHANGELOG.md)

## Privacidad

No subir bases SQLite, telemetría privada sin autorización, tokens, cookies, contraseñas, claves ni credenciales. El repositorio debe contener código, documentación, pruebas y ejemplos sintéticos o anonimizados.

## Estado técnico

La aplicación importada aún no integra la API espacial de U2 Mod Loader ni dibuja trayectorias mundiales validadas. Los detalles marcados como pendientes de verificar no deben tratarse como implementados. Conservá `docs/` y la base local al actualizar; no copies datos privados al repositorio.
