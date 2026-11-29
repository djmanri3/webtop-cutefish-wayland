# Procedencia del empaquetado

`debian/control`, `debian/rules` y `debian/copyright` se basan en
`debian/cutefish-compositor/debian/` del repositorio oficial
https://github.com/cutefishos/packaging, revisión
`d69937893119e4f6fbfb31ab9e38c25ce43cca45`.

Las adaptaciones locales añaden gettext y Ninja a Build-Depends, fijan el directorio
CMake `build`, conservan todos los destinos de instalación originales y añaden
la aplicación nativa, extensión de Chromium y puente local incluidos por
`crystal-glass/CMakeLists.txt`. El puente declara explícitamente sus dependencias
`python3` y `libglib2.0-bin`; el resto se calcula mediante `dh_shlibdeps`.
El archivo `cutefish-compositor.links` registra la extensión en el directorio
que carga automáticamente el lanzador Debian de Chromium. El changelog
identifica la variante con una versión superior a 1.0-1; el nombre del paquete
sigue siendo `cutefish-compositor` para que APT gestione la actualización.

Se construyen paquetes binarios con debhelper; no se genera un paquete fuente.
El Dockerfile aplica los parches antes de invocar `dpkg-buildpackage`. Las
herramientas de Debian calculan las dependencias compartidas y los checksums.
`scripts/verify-package.sh` valida versión, nombre, recursos y dependencias antes
de exportar el DEB desde el builder. Los paquetes de depuración que Debian pueda
generar no se instalan en la imagen final.
