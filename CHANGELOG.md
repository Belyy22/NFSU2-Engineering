# Changelog

Todos los cambios relevantes del proyecto se documentarán aquí.

## [0.6.6-alpha] — 2026-12-26

### Added
- Fuente recuperada de la aplicación local bajo `application/`, excluyendo `__pycache__` y bytecode.
- Emparejamiento de extensión con códigos temporales, de un solo uso y regenerables.
- Persistencia del token del servicio cifrada mediante Windows DPAPI para el usuario actual.
- Versión canónica en `application/VERSION.txt` y sincronizador para los campos de versión del manifest.
- Identidad de desarrollo de extensión fijada con clave pública en `manifest.json`.
- Pruebas automatizadas de autenticación y aislamiento de datos para las pruebas.
- Integración de README de aplicación con enlaces y privacidad del repositorio.

### Notes
- Se preserva SQLite en `%LOCALAPPDATA%\NFSU2Engineering\engineering.sqlite3`; las pruebas usan almacenamiento temporal.
- La API espacial de U2 Mod Loader no se integra en esta versión.
- El ZIP original contenía una clave fija en código y un `.pyc`; ambos quedaron fuera de los archivos importados.
- La identidad pública permite cargar la extensión desempaquetada con un ID estable. Para distribuir una extensión firmada se necesita una clave privada compatible, que no está en el repositorio.
