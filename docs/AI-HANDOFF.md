# Guía para continuar el proyecto con otra IA

## Lectura obligatoria antes de programar

1. Leer `docs/APP-GOALS.txt` primero. Es el documento normativo de objetivos aprobado por el usuario. No cambiar, retirar ni reinterpretar sus objetivos sin consentimiento explícito.
2. Leer README.md, ROADMAP.md, CHANGELOG.md y toda la documentación de `docs/`.
3. Revisar el código y los commits más recientes antes de proponer cambios.
4. Confirmar la versión instalada por el usuario y compararla con `application/VERSION.txt` y el changelog.
5. Distinguir siempre lo documentado, lo implementado, lo probado automáticamente y lo validado en el juego real.

## Decisiones de producto que no deben perderse

- Tres escalas complementarias: microanálisis (respuesta inmediata a controles), macroanálisis (maniobra completa) y largo plazo (curvas/regiones, tramos, carreras y paseos).
- La estabilidad es una variable medida, nunca un requisito general para admitir una maniobra. Derrapes, transiciones, ángulos altos y trompos pueden ser datos útiles o comportamientos intencionales.
- Comparar respuestas condicionadas por estado inicial, velocidad, controles, superficie y contexto pertinente. No exigir trayectorias ni resultados finales idénticos: la diferencia de velocidad final, trayectoria o ángulo puede ser el efecto buscado.
- Separar órdenes del conductor, ángulo de dirección, orientación del vehículo, vector de movimiento, yaw y ángulo de derrape.
- Confianza significa exclusivamente confianza en que una predicción de respuesta del vehículo se aproxime al resultado real. No es porcentaje de mejora ni calidad de registros. Debe basarse en pruebas independientes, consistencia, dispersión, cobertura contextual, calidad de señales y validación posterior; puede subir o bajar.
- La interfaz principal debe ser minimalista; los datos crudos, muestras y evidencia quedan disponibles mediante «Ver más».
- El mapa debe usar posición, velocidad y orientación reales verificadas de U2 Mod Loader.
- El optimizador de caja debe respetar límites de sliders del juego y optimizar fuerza tractora/aceleración y uso de la curva de motor, no potencia idéntica por marcha.
- Las comparaciones observacionales no demuestran causalidad.

## Estado del repositorio

- Rama de trabajo del banco de reglajes: `feature/default-baseline-tuning-lab`.
- PR #1 permanece draft y apunta a `main`.
- `main` no debe modificarse ni recibir merge sin aprobación explícita del usuario.
- `docs/APP-GOALS.txt` fue aprobado el 2026-12-27. Cualquier cambio posterior requiere nueva autorización.
- El banco actual incorpora una primera base para Default de fábrica explícito por vehículo/paquete/perfil. No equivale a un motor predictivo terminado.
- La integración con U2 Mod Loader, mapas validados, micro/macro/largo plazo completos, predicciones calibradas y optimizador de caja siguen siendo trabajo pendiente salvo evidencia posterior en código y pruebas.

## Recuperación y aplicación local

El código de NFSU2 Engineering Local fue importado en `application/`. `application/VERSION.txt` es la fuente canónica de versión. La identidad de desarrollo se fija mediante la clave pública `key` del manifest; no agregar claves privadas al repositorio. La integración con U2 Mod Loader sigue pendiente de validar e implementar.

La aplicación local utiliza extensión Chromium, servicio Python en 127.0.0.1:8765, SQLite y dashboard. La base real del usuario está en `%LOCALAPPDATA%\NFSU2Engineering\engineering.sqlite3`. No probar sobre esa base sin backup y autorización explícita.

## Restricciones importantes

- El usuario juega con teclado, no volante/pedales.
- No pedirle que inspeccione miles de líneas CSV manualmente; construir diagnósticos legibles.
- No borrar ni recrear la base de datos.
- No afirmar que una base queda byte-por-byte intacta al iniciar: el servidor puede aplicar schema/migraciones y marcar sesiones viejas como interrumpidas.
- No apuntar pruebas a `%LOCALAPPDATA%\NFSU2Engineering`; usar directorios temporales.
- No versionar tokens DPAPI, logs, bases locales, telemetría ni bytecode.
- No cambiar filtros/umbrales por intuición.
- No confundir ángulo de dirección con trayectoria real durante un derrape.
- No afirmar que un widget, API o release está listo sin haberlo probado.
- No solicitar ni compartir códigos de emparejamiento, tokens, contraseñas, cookies o MFA.

## Cómo colaborar

- Explicar el motivo de cada cambio técnico.
- Mantener CHANGELOG actualizado con versión, estado y validación.
- Ejecutar pruebas de sintaxis y pruebas de integración pertinentes.
- Documentar campos, unidades y fuentes.
- Separar commits funcionales y cambios de documentación.
- Mantener datos personales fuera del repositorio.
- Si una decisión técnica requiere modificar un objetivo aprobado, detenerse y pedir autorización antes de hacerlo.
