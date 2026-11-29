# Cutefish Webtop (Wayland + Selkies)

Sabor personalizado de Webtop para ejecutar el escritorio **Cutefish actual**, con su propio compositor Wayland, desde el navegador. Utiliza la misma base oficial `linuxserver/baseimage-selkies` que Webtop, con su interfaz web, autenticación, audio y servicios s6.

```bash
docker compose -f docker-compose.yml up -d --build
```

Abre **https://IP_DEL_HOST:3001** desde cualquier equipo de la red y acepta el certificado local autofirmado. **El acceso no requiere usuario ni contraseña.** El puerto escucha en todas las interfaces IPv4 por defecto. Cualquier persona que pueda alcanzar ese puerto puede controlar el escritorio y sus archivos.

No es necesario crear `.env` para arrancar. Opcionalmente copia `.env.example` a `.env` para cambiar puerto, zona horaria o identificadores de usuario.

```bash
docker compose logs -f cutefish
docker compose ps
docker compose down
```

El perfil y los archivos persisten en el volumen `cutefish-config`. `docker compose down` lo conserva; `docker compose down -v` lo elimina.


## Crystal Glass nativo

Abre **Crystal Glass Settings** desde el lanzador o ejecuta `cutefish-crystal-glass-settings` en un terminal del escritorio. Está escrita en C++ con **Cutefish Toolkit**, con deslizadores de 0 a 100 %, cuatro interruptores, restauración, perfiles Crystal/Soft/Prism y exclusiones por application ID. Los cambios se aplican inmediatamente, también a las ventanas abiertas, y se guardan antes de confirmarlos a la aplicación. Un error de escritura o una entrada inválida se muestra en la interfaz.

El compositor utiliza su propio motor EGL de blur y cristal en Wayland. El material se aplica a las ventanas con rol `Normal`, independientemente del toolkit: Cutefish, Qt, GTK, Chromium y clientes XWayland. Escritorio, dock, paneles, notificaciones, selectores, ventanas emergentes y ventanas a pantalla completa quedan fuera. Las aplicaciones XWayland reciben el efecto a través del compositor Wayland; no se utiliza Picom ni se añade un compositor X11. Las exclusiones desactivan el material personalizado y conservan los efectos que la aplicación solicite por sus protocolos nativos.

| Parámetro | Predeterminado | Conversión al motor nativo |
| --- | ---: | --- |
| Transparencia | 25 % | Opacidad del fondo = `1 - porcentaje / 100`; alfa original del cliente conservado |
| Blur | 25 % | Sigma 0–12 px con cristal, 0–40 px con blur simple |
| Esquinas redondeadas | 45 % | Radio 0–40 px, limitado por la geometría |
| Anchura del bisel | 55 % | 0–40 px |
| Profundidad | 50 % | 0–32 px |
| Refracción | 40 % | Índice 1–2,5; desplazamiento 0–60 px |
| Aberración cromática | 5 % | Fracción 0–1 del desplazamiento |
| Reflejos | 15 % | Intensidad especular 0–1 |
| Iluminación de bordes | 75 % | Brillo del borde 0–1 |
| Sombreado interior | 10 % | Oclusión ambiental 0–1 |
| Saturación | 100 % | 0 = gris, 100 = saturación original |
| Tinte | 5 % | Alfa del tinte blanco 0–1 |

**YouTube: proteger contenido mediante extensión** está activado por defecto. El Chromium incluido carga automáticamente la extensión local de `crystal-glass/chromium-extension/`. En YouTube, comunica los rectángulos de fondos CSS neutros y de contenido protegido al compositor. El vídeo, las imágenes, SVG, canvas, controles, diálogos e imágenes CSS conservan sus píxeles originales, incluidos los grises y negros. En texto sobre fondos uniformes se conservan los glifos y se recompone su suavizado sobre el fondo transparente. Los fondos se componen con la transparencia elegida mediante regiones separadas, sin aplicarles la heurística por color. La barra de pestañas y de direcciones permanece opaca.

Esta integración funciona junto con **Fondos grises y negros; proteger contenido (aproximado)**. Ambos interruptores deben estar activados. Si se desactiva este último, se solicita transparencia uniforme también sobre el contenido. Con la integración activada, las demás páginas de Chromium permanecen opacas: el alcance actual es YouTube, no toda la web. La geometría se vuelve a medir cada 200 ms, también para animaciones CSS que no generan mutaciones DOM. Los cambios de pestaña, desplazamiento, tamaño, zoom y navegación invalidan las regiones; se recupera la transparencia cuando llega una geometría válida. Si falta la extensión o su puente, hay títulos duplicados, geometría incompatible o informes caducados, el contenido queda opaco. La interfaz muestra cuántas ventanas tienen informes válidos.

El texto con colores CSS compatibles ya no conserva rectángulos opacos detrás de las líneas: la extensión comunica los colores calculados de fondo y tinta, y el shader elimina el fondo mezclado en los bordes del glifo antes de componerlo sobre el escritorio. La cobertura del texto se procesa sólo dentro de esas regiones y nunca dentro de las imágenes o vídeos protegidos. Se comprueban texto claro sobre oscuro, oscuro sobre claro y los píxeles inesperados, que conservan su aspecto original. Los estilos no compatibles (por ejemplo, filtros, mezclas o fondos de imagen) conservan sus píxeles; pueden quedar zonas adicionales opacas en esos casos o cuando hay elementos superpuestos y geometrías complejas. Los informes DOM son asíncronos respecto al fotograma Wayland: no se garantiza sincronización perfecta durante animaciones o cambios rápidos. El zoom de página está contemplado; zoom por pellizco, paneles laterales, desplazamiento horizontal y páginas demasiado complejas utilizan el fallback opaco. La pantalla completa conserva la exclusión global existente.

Fuera de Chromium, o al desactivar la integración, el modo aproximado admite tonos neutros desde negro hasta blanco, conserva colores y protege detalle mediante muestras locales. También mantiene opacos los búferes YUV identificados. Las imágenes y vídeos ya mezclados en RGB pueden verse afectados: esta heurística no distingue semánticamente una imagen gris lisa de un fondo. Las exclusiones por ID mantienen disponible la protección completa de una aplicación.

### Extensión y puente local de Chromium

El paquete instala la extensión en `/usr/share/cutefish-crystal-glass/chromium-extension`, el host de native messaging en `/usr/libexec/cutefish-crystal-glass-native` y su manifiesto en `/etc/chromium/native-messaging-hosts/org.cutefish.crystal_glass.json`. Su ID fijo es `fhhplccihmngcanbokciiolfcpkdicnl`, derivado de la clave pública del manifiesto; no se necesita una clave privada. Sólo tiene permiso `nativeMessaging` y acceso a `https://www.youtube.com/*` y `https://m.youtube.com/*`. No utiliza CDP ni abre puertos de depuración en producción.

La extensión envía título, foco, medidas, zoom, marca temporal, rectángulos y colores CSS calculados; no envía URLs, cookies, texto del DOM, imágenes ni fotogramas. El título se usa para asociar una ventana Wayland de forma conservadora; si hay coincidencias ambiguas no se aplica transparencia. Estos datos son transitorios y no se guardan en el JSON de ajustes. El puente sólo acepta el origen de esa extensión y utiliza el bus de sesión del mismo usuario. Los mensajes están limitados a 1 MiB y 4096 rectángulos por lista y 2048 fragmentos de texto; los informes tienen una validez máxima de 900 ms y se rechazan si llegan con más de 500 ms de antigüedad.

El campo transitorio `text` contiene listas `[x,y,ancho,alto,fondoR,fondoG,fondoB,tintaR,tintaG,tintaB]`, con coordenadas CSS y colores sRGB entre 0 y 255. No contiene los caracteres. Las regiones protegidas de medios tienen prioridad; fondo uniforme, texto y contenido protegido se dibujan por separado. Las regiones de texto con el mismo par de colores se agrupan y se almacenan hasta el siguiente cambio, evitando recalcular la partición en cada fotograma.

El paquete instala un enlace en `/usr/share/chromium/extensions/cutefish-crystal-glass`; el lanzador Debian carga automáticamente las extensiones de ese directorio junto con las demás instaladas. Si pasas explícitamente `--load-extension=...` en la línea de órdenes, añade también `/usr/share/cutefish-crystal-glass/chromium-extension` a tu lista. Tras actualizar la imagen, cierra y abre Chromium una vez para cargar la nueva extensión. Los cambios de aspecto posteriores siguen siendo inmediatos. La integración de extensión está instalada para **Chromium de la imagen**; Chrome PA/proot conserva su funcionamiento, pero requiere instalar el host y la extensión dentro de su propio entorno para disponer de esta protección.

**Activar efectos** controla el efecto personalizado completo. **Material Crystal Glass** alterna entre cristal y blur simple manteniendo transparencia y esquinas. Los perfiles modifican los doce parámetros visuales y conservan interruptores y exclusiones. Restaurar recupera todos los valores predeterminados, incluidos los cuatro interruptores y exclusiones. Un 0 % de blur usa el mínimo numérico del filtro nativo (0,05 de sigma) para evitar divisiones por cero.

El modo seleccionado también alcanza las subsuperficies de una ventana, incluido contenido GPU de Chromium. El blur original del cliente se conserva por separado: `forcedGlass()` da prioridad al rectángulo personalizado; `alpha()` conserva el mínimo efectivo para la clasificación; `contentAlpha()` conserva la opacidad del contenido en modo selectivo; `isOpaque()` comprueba el alfa conservador. En el modo aproximado, el shader aplica el factor Crystal por píxel; con las regiones de Chromium, el renderer dibuja por separado fondo y contenido mediante lotes de rectángulos con su mapeo de textura original. Al desactivar el modo selectivo, la transparencia es uniforme. Renderizado, daño, muestras del fondo y elegibilidad para planos de hardware consultan las propiedades efectivas. Los cambios de configuración, application ID, geometría, contenido, rol y estado actualizan el controlador visual. `notifyChanged()` invalida las revisiones de la escena y su caché de fondo incluso si la aplicación está inactiva.

Los doce valores predeterminados y los perfiles están centralizados en `crystal-glass/schema.h`; las conversiones a unidades del motor están en `settings.cpp`. No hay que recompilar para ajustar el aspecto.

### Persistencia y D-Bus

El servicio pertenece al compositor: no necesita otro demonio ni activación independiente. Nombre e interfaz: `org.cutefish.CrystalGlass`; objeto: `/org/cutefish/CrystalGlass`.

| Método / señal | Firma | Resultado |
| --- | --- | --- |
| `GetSettings` | `→ s` | Configuración completa como JSON |
| `UpdateSettings` | `s → b` | Objeto JSON parcial; `true` sólo después de validar y guardar |
| `Reset` | `→ b` | Restaura y guarda los valores predeterminados |
| `SettingsChanged` | señal sin argumentos | Volver a consultar; la interfaz gráfica se sincroniza |
| `UpdateBrowserRegions` | `s → b` | Valida un informe transitorio de geometría y colores de la extensión |
| `ClearBrowserRegions` | `s → b` | Invalida las regiones asociadas a su clave de ventana |
| `GetBrowserStatus` | `→ s` | JSON con ventanas, informes válidos, rectángulos y ventanas en espera |
| `BrowserRegionsChanged` | señal sin argumentos | Regiones actualizadas o caducadas |

Ejecuta estas órdenes **dentro de la sesión de Cutefish**, para usar su bus:

```bash
gdbus call --session --dest org.cutefish.CrystalGlass \
  --object-path /org/cutefish/CrystalGlass \
  --method org.cutefish.CrystalGlass.GetSettings

gdbus call --session --dest org.cutefish.CrystalGlass \
  --object-path /org/cutefish/CrystalGlass \
  --method org.cutefish.CrystalGlass.UpdateSettings \
  '{"transparency":25,"blur":25,"backgroundOnly":true,"excludedApplications":["chromium"]}'

gdbus call --session --dest org.cutefish.CrystalGlass \
  --object-path /org/cutefish/CrystalGlass \
  --method org.cutefish.CrystalGlass.Reset
```

Las claves de porcentaje son `transparency`, `blur`, `rounding`, `bevel`, `depth`, `refraction`, `chroma`, `reflections`, `edgeLight`, `innerShadow`, `saturation` y `tint`. `enabled`, `material`, `backgroundOnly` y `chromiumIntegration` son booleanos; `excludedApplications` es una lista de IDs exactos, sensible a mayúsculas. Se rechazan claves desconocidas, tipos incorrectos y porcentajes fuera de rango, sin aplicar parcialmente el objeto. No se permiten listas de más de 512 IDs ni IDs vacíos o de más de 255 bytes.

La configuración se guarda como JSON en `$XDG_CONFIG_HOME/cutefish/crystal-glass.json`, con fallback en `~/.config/cutefish/crystal-glass.json`. En Webtop el directorio personal persistente es `/config`. Se escribe en un archivo temporal privado, se sincroniza y se sustituye mediante `rename`, evitando archivos parcialmente escritos. Un archivo inexistente utiliza los valores predeterminados; uno inválido se ignora completo y deja un aviso en el registro. Las claves omitidas en un archivo válido heredan sus valores predeterminados. El archivo se lee al iniciar; para cambios en caliente utiliza la aplicación o D-Bus. No hace falta recompilar, reiniciar el compositor ni cerrar sesión.

### Compilación y paquetes

Se conserva la base `ghcr.io/linuxserver/baseimage-selkies:debiantrixie`, fijada mediante su digest. La etapa `builder` obtiene el commit completo `1c0a07717e147d625dcd5cc7014a6af329006dcd`, comprueba y aplica `remote.patch` y después `crystal-glass.patch`. El código independiente de `crystal-glass/` se copia junto al compositor. `packaging/debian/` adapta el empaquetado oficial de Cutefish (reglas debhelper, dependencias y copyright) para incluir en **un único paquete** el compositor, la aplicación, icono, entrada del lanzador, interfaz D-Bus, extensión de Chromium y puente native messaging. Las dependencias de ejecución incluyen `python3` y `libglib2.0-bin` para el puente.

El nombre interno continúa siendo `cutefish-compositor`, versión `1.0-1+crystalglass.6`, superior a `1.0-1` y a la versión nightly `1.0~git…` del commit. `dh_shlibdeps` calcula las dependencias reales de los ejecutables. El Dockerfile instala el DEB con APT para resolverlas, en lugar de sobrescribir a mano el binario de un paquete instalado. Las herramientas y cabeceras añadidas para compilar están en la etapa builder, de la que sólo se copian los paquetes a la imagen final. También se retiran de la etapa final GCC, G++, Make y CMake que ya venían en la base; se conservan sus bibliotecas de ejecución y el preprocesador requerido por utilidades existentes. Se conservan la sesión, servicios s6, variables, Pixelflux, Selkies y recursos del compositor, incluidas sus traducciones (compiladas con `gettext`).

```bash
# Imagen completa para la arquitectura del anfitrión
docker build --build-arg BUILD_JOBS=4 -t cutefish-crystal-glass:local .

# Exportar los paquetes, sin generar la imagen de ejecución
docker build --target packages --output type=local,dest=dist .
dpkg-deb --info dist/cutefish-compositor_*.deb
dpkg-deb --contents dist/cutefish-compositor_*.deb
scripts/verify-package.sh dist/cutefish-compositor_*.deb

# Publicación multiarch (requiere un builder con ambas arquitecturas o QEMU)
docker buildx build --platform linux/amd64,linux/arm64 \
  --build-arg BUILD_JOBS=4 -t TU_REGISTRO/cutefish-crystal-glass:latest --push .
```

Los paquetes son de la arquitectura de cada etapa de Docker: no se ejecuta una compilación cruzada con bibliotecas del anfitrión. PipeWire y SPA se descubren con `pkg_check_modules(... IMPORTED_TARGET libpipewire-0.3 libspa-0.2)` y sus rutas se propagan al objetivo de la shell; no se codifican rutas `x86_64-linux-gnu` ni `aarch64-linux-gnu`. El workflow existente ya construye ambas plataformas.

Para desarrollar fuera del Dockerfile, utiliza Debian Trixie y el repositorio firmado de Cutefish configurado como en la etapa `desktop`. Instala las dependencias de `Build-Depends` de `packaging/debian/control`, además de `build-essential`, `git` y `dpkg-dev`, y prepara el código:

```bash
TASK_REPO="$PWD"
git clone https://github.com/cutefishos/cutefish-compositor.git /tmp/crystal-compositor
cd /tmp/crystal-compositor
git checkout --detach 1c0a07717e147d625dcd5cc7014a6af329006dcd
git apply "$TASK_REPO/patches/remote.patch"
git apply "$TASK_REPO/patches/crystal-glass.patch"
cp -a "$TASK_REPO/crystal-glass" .
cp -a "$TASK_REPO/packaging/debian" .
DEB_BUILD_OPTIONS="parallel=4 nocheck" dpkg-buildpackage --build=binary --no-sign
```

### Pruebas de Crystal Glass

En el árbol preparado, con las dependencias anteriores y `python3`, `dbus`, `libglib2.0-bin` y Mesa disponibles:

```bash
cmake -S . -B build-tests -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_INSTALL_PREFIX=/usr -DCRYSTAL_GLASS_TESTS=ON
cmake --build build-tests --target crystal-glass-tests --parallel 4
TASK_TEST_HOME="$(mktemp -d)"
mkdir -p "$TASK_TEST_HOME/config" "$TASK_TEST_HOME/runtime"
chmod 700 "$TASK_TEST_HOME/runtime"
HOME="$TASK_TEST_HOME" XDG_CONFIG_HOME="$TASK_TEST_HOME/config" \
  XDG_RUNTIME_DIR="$TASK_TEST_HOME/runtime" LIBGL_ALWAYS_SOFTWARE=1 \
  dbus-run-session -- python3 "$TASK_REPO/tests/crystal-glass-dbus.py" \
  "$PWD/build-tests/crystal-glass/crystal-glass-tests"
rm -rf "$TASK_TEST_HOME"
```

Estas pruebas usan un HOME y un bus privados: verifican límites de los doce porcentajes, JSON incorrecto, alfa efectivo, prioridad frente al blur nativo, subsuperficies, ventanas existentes, exclusiones por ID, roles, pantalla completa, restauración, daño y píxeles reales mediante EGL surfaceless. También llaman al servicio por D-Bus y comprueban rechazo transaccional y persistencia entre procesos. Las pruebas previas de Selkies, Chromium y scroll siguen disponibles en `tests/`.

Validación realizada en **linux/amd64**: compilación completa del compositor y la aplicación, generación e instalación del DEB, verificación de sus recursos y dependencias, pruebas C++/D-Bus/EGL, fallback de configuración sin `XDG_CONFIG_HOME`, regresión de scroll, arranque de la imagen final con estado `healthy`, Chromium en Wayland y manejo gráfico de deslizadores, perfiles, material, exclusiones y restauración a través de Selkies. Se ha comprobado que la imagen final no contiene GCC, G++, Make, CMake ni las herramientas añadidas por el builder. La revisión `1.0-1+crystalglass.2` corrige el área de entrada de la cabecera de Crystal Glass Settings; cerrar y minimizar se han comprobado con clics reales a través de Selkies. La revisión `1.0-1+crystalglass.3` añade el modo aproximado de fondo, comprobado también con una imagen y un vídeo en reproducción dentro de Chromium a través de Selkies: las pruebas EGL comprueban fondos neutros, colores, detalle en escala de grises, transparencia del fondo al 100 %, alfa original del cliente, alternancia dinámica y aislamiento del estado del shader. La revisión `1.0-1+crystalglass.4` elimina el bloqueo por esquinas y distingue vídeo YUV de ventanas RGB aceleradas. Sus pruebas cubren una rampa completa de grises con esquinas de color y una textura externa EGLImage real, además de la protección del contenido multimedia identificado. La revisión `1.0-1+crystalglass.5` añade las regiones DOM de YouTube: pruebas EGL y de extremo a extremo conservan imágenes y vídeo grises al 100 % de transparencia con desplazamiento, zoom y redimensionado, mientras el fondo se vuelve transparente. También comprueban la invalidación al navegar y el fallback opaco al desconectar el puente. Se ha probado además YouTube real en tema oscuro nativo (`rgb(15,15,15)`), con reproducción, conservación de vídeo/miniaturas y transparencia del fondo negro al 100 %. La revisión `1.0-1+crystalglass.6` sustituye los fondos rectangulares de las letras por composición del glifo: las pruebas EGL verifican fondo, tinta gris, suavizado, colores inesperados y reconstrucción al 0 % en texturas normales y EGLImage. La prueba de Chromium compara también los huecos entre letras y los píxeles sólidos de los glifos. La variante arm64 está contemplada por el Dockerfile y el workflow; no se ha ejecutado su compilación en esta validación.

La prueba de regiones usa un perfil temporal y una página local determinista con imagen y vídeo grises. Cambia los ajustes del escritorio de prueba: ejecútala **sólo en un contenedor desechable**, sin montar tu volumen habitual. Requiere Pillow y websockets del Python incluido en Selkies. Compara capturas reales del compositor con y sin efecto, no sólo capturas de Chromium:

```bash
docker run -d --name crystal-dom-test --shm-size=1g \
  -e SELKIES_MANUAL_RESOLUTION=true -e SELKIES_MANUAL_WIDTH=1600 \
  -e SELKIES_MANUAL_HEIGHT=1000 cutefish-crystal-glass:local
# Esperar a que docker inspect muestre healthy.
docker cp tests/youtube-dom-integration.py crystal-dom-test:/tmp/youtube-dom-integration.py
docker exec -u abc crystal-dom-test /lsiopy/bin/python3 /tmp/youtube-dom-integration.py
# Opcional: YouTube real, tema oscuro nativo, reproducción y comparación de píxeles.
# Necesita conexión a YouTube; utiliza otro perfil temporal.
docker cp tests/youtube-dark-integration.py crystal-dom-test:/tmp/youtube-dark-integration.py
docker exec -u abc crystal-dom-test /lsiopy/bin/python3 /tmp/youtube-dark-integration.py
docker cp crystal-dom-test:/tmp/crystal-youtube-artifacts ./crystal-youtube-artifacts
docker rm -fv crystal-dom-test
# Framing, origen autorizado, desconexión y recursos del puente, sin escritorio:
python3 tests/chromium-native.py
```

## Carpetas y archivos del proyecto

### Raíz del proyecto

| Archivo | Función |
| --- | --- |
| `Dockerfile` | Construye la imagen por etapas: instala Cutefish sobre la base Selkies, descarga la revisión fijada de su compositor, aplica primero `remote.patch` y después `crystal-glass.patch`, genera el paquete DEB y lo instala en la imagen final con Chromium. |
| `docker-compose.yml` | Define el servicio, la construcción de la imagen, el puerto HTTPS, el acceso desde la red sin contraseña, la resolución automática, el volumen persistente y la política de reinicio. |
| `.env.example` | Plantilla opcional con dirección de escucha, puerto, zona horaria, UID/GID y número de tareas de compilación. |
| `.env` | Configuración local que Docker Compose lee automáticamente para sustituir los valores de la plantilla. No se incluye en Git ni se envía a la construcción de la imagen. |
| `.dockerignore` | Excluye del contexto de construcción los archivos locales, `.work/`, las pruebas, los registros y otros archivos que la imagen no necesita. |
| `.gitignore` | Evita añadir a Git la configuración local, archivos temporales, registros y posibles datos de usuario. |
| `crystal-glass/` | Código independiente del servicio, esquema, perfiles, aplicación nativa, recursos y pruebas C++ de Crystal Glass. |
| `packaging/` | Empaquetado Debian adaptado del oficial y procedencia documentada. |
| `LICENSE` | Licencia BSD-3-Clause del código nuevo de esta integración. Los componentes originales mantienen sus propias licencias. |
| `README.md` | Explica instalación, estructura, funcionamiento, configuración, limitaciones y pruebas. |

### `docker/`: archivos que se instalan dentro de la imagen

| Archivo | Función y destino |
| --- | --- |
| `cutefish.asc` | Clave pública usada por APT para verificar la firma del repositorio de paquetes de Cutefish. Se instala en `/etc/apt/keyrings/cutefish.asc`. |
| `startwm_wayland.sh` | Arranca la sesión de Cutefish dentro del compositor Wayland de Webtop. Prepara las variables de sesión, el directorio de sockets de Xwayland, la limpieza de bloqueos obsoletos de Chromium y la compatibilidad de las aplicaciones proot ya instaladas. Se instala en `/defaults/startwm_wayland.sh`, donde lo ejecutan los servicios de la base Selkies. |
| `healthcheck.sh` | Comprueba que están activos Cutefish y Selkies, que existe el socket Wayland y que responde el servidor HTTPS. Se instala como `/usr/local/bin/cutefish-healthcheck`; Docker lo usa para mostrar el estado `healthy` o `unhealthy`. |
| `chromium-flags` | Configuración que añade `--no-sandbox`, `--ozone-platform=wayland`, `--no-first-run` y la corrección del scroll preciso de Chromium al abrirlo. Se instala en `/etc/chromium.d/webtop`, que lee el lanzador de Debian tanto desde el menú como desde el terminal. |
| `selkies-proot` | Adaptador del lanzador proot del panel de aplicaciones. Selecciona el socket `cutefish-0` y prepara el arranque Wayland de Chrome PA. Se instala en `/usr/local/bin/selkies-proot`; delega las operaciones en el script original de Selkies, conservado dentro de la imagen como `/usr/local/libexec/selkies-proot-upstream`. |

### `patches/`: modificaciones del compositor original

| Archivo | Función |
| --- | --- |
| `crystal-glass.patch` | Integra el material configurable en `SurfaceNode`, su clasificación, transparencia y renderizado; actualiza las ventanas mediante el controlador visual y publica el servicio D-Bus. Resuelve PipeWire y SPA mediante objetivos importados de pkg-config. |
| `remote.patch` | Parche de código fuente aplicado con `git apply` antes de compilar Cutefish. Añade la salida Wayland anidada hacia Pixelflux, renderizado EGL sin monitor físico, buffers compartidos, entrada de teclado y ratón, importación del mapa de teclas y cambios de resolución del escritorio. También ajusta CMake y la publicación de la configuración de pantalla para integrar esas funciones. |

El parche contiene las diferencias respecto al código original, incluidos los archivos nuevos `src/core/remote_desktop.cpp`, `src/core/remote_desktop.h` y `src/core/remote_scroll.h`. No es un programa que se ejecute por separado: sus cambios quedan integrados en el binario `cutefish-compositor` de la imagen. La configuración de Chromium se encuentra en `docker/chromium-flags`.

### `scripts/`: utilidades para el equipo anfitrión

| Archivo | Función |
| --- | --- |
| `build-packages.sh` | Construye el paquete dentro de la etapa builder y exporta los DEB verificados a `/packages`. |
| `verify-package.sh` | Comprueba el nombre y la versión del paquete, ejecutables, recursos y dependencias de ejecución. |
| `setup.sh` | Copia `.env.example` a `.env` si todavía no existe. Conserva cualquier configuración local existente. Es opcional: Compose ya tiene valores predeterminados para arrancar sin este paso. |

### `tests/`: pruebas de funcionamiento

| Archivo | Función |
| --- | --- |
| `browser-smoke.cjs` | Usa Playwright para entrar en Webtop, abrir el terminal con el ratón y escribir una orden con símbolos y redirección. Comprueba dentro del contenedor el archivo generado, lo elimina y guarda una captura en `.work/browser-smoke.png`. |
| `browser-resize.cjs` | Comprueba el acceso sin credenciales y cambia la ventana entre 1366 × 768, 390 × 844 y 1920 × 1080. Compara el tamaño del vídeo con la resolución Wayland interna y guarda capturas en `.work/resize-*.png`. |
| `scroll-integration.py` | Abre un Chromium temporal y envía pasos de rueda mediante el WebSocket de Selkies. Comprueba los eventos recibidos, la distancia de los pasos, el desplazamiento horizontal, la ausencia de movimiento residual y que 12 píxeles de scroll preciso lleguen como 12, no como 144. Con `--proot` prueba Chrome PA. |
| `scroll-events.py` | Extrae del parche el adaptador de scroll real y lo prueba con un compilador C++20: orden de eventos, pasos normales, fracciones de rueda de alta resolución, ejes simultáneos y fin del gesto. No necesita un contenedor en marcha. |
| `wayland-size.c` | Cliente pequeño del protocolo Wayland que consulta el modo actual de `wl_output`. Se compila como `.work/wayland-size` y se copia al contenedor para que la prueba de resolución pueda verificar lo que ven las aplicaciones. |
| `chromium-smoke.py` | Prueba ejecutada dentro del contenedor: abre Chromium gráfico con un perfil temporal, comprueba los argumentos automáticos y verifica que una página se renderiza en Wayland. Con `--proot` verifica Chrome PA mediante `selkies-proot run chrome`. Cierra la instancia de prueba y elimina su perfil al terminar. |
| `youtube-dom-integration.py` | Prueba Chromium/puente/compositor con imagen y vídeo grises al 100 %, scroll, zoom, tamaño y fallback al navegar o desconectar; sólo en un contenedor desechable. |
| `youtube-dark-integration.py` | Prueba opcional de red sobre YouTube real en su tema oscuro nativo: reproduce vídeo y compara vídeo, miniaturas y fondo negro al 100 %. Sólo en un contenedor desechable. |
| `chromium-native.py` | Comprueba framing de native messaging, origen autorizado, limpieza al desconectar y correspondencia del ID de extensión. |
| `crystal-glass-dbus.py` | Comprueba el servicio, validación, persistencia y reinicio de procesos; ejecuta las pruebas C++ de política de ventanas y píxeles EGL con HOME y bus privados. |
| `render-stats.py` | Consulta por D-Bus cinco muestras de la frecuencia real de renderizado del compositor, para compararla con el objetivo de 60 FPS. |

### `.work/`: material local de desarrollo y resultados

Esta carpeta no se incluye en Git ni en el contexto de construcción de Docker. Su contenido puede variar entre ejecuciones; no es necesario para construir la imagen ni para arrancar el escritorio.

| Archivo o subcarpeta | Función |
| --- | --- |
| `compositor/` | Copia local del código de Cutefish utilizada durante el desarrollo para preparar y revisar `patches/remote.patch`. La construcción de Docker descarga su propia copia. |
| `core/`, `packaging/` | Copias de los proyectos de sesión y empaquetado de Cutefish consultadas para estudiar el arranque, las dependencias y el repositorio APT. |
| `selkies/`, `selkies-source/`, `webtop/`, `pixelflux/` | Copias de los proyectos originales consultadas para integrar la transmisión web, el compositor exterior y la entrada del navegador. |
| `browser/` | Instalación local de Playwright y scripts auxiliares utilizados durante las pruebas del navegador. |
| `make-patch.py`, `resize-output.py` | Scripts auxiliares usados durante el desarrollo inicial para modificar la copia local del compositor. La construcción actual aplica directamente `patches/remote.patch` y no ejecuta estos scripts. |
| `wayland-size` | Ejecutable local generado a partir de `tests/wayland-size.c`. |
| `Packages.gz` | Copia del índice de paquetes de Cutefish consultada durante la preparación de la imagen. |
| `*.log` | Registros de descargas, construcciones y pruebas; sirven para diagnosticar fallos y comprobar resultados. |
| `*.png` | Capturas de las pruebas de escritorio, Chromium, entrada y adaptación de resolución. |

Los datos persistentes del escritorio no se guardan en `.work/`: están en el volumen de Docker `cutefish-config`, montado como `/config` dentro del contenedor. Allí se conservan los archivos del usuario, la configuración de Cutefish y el perfil de Chromium.

## Arquitectura

```text
Navegador ← HTTPS / Selkies → Pixelflux (Wayland)
                                     ↑ superficie Wayland, vídeo + entrada
                            cutefish-compositor
                                     ↑ socket cutefish-0
                              Aplicaciones Cutefish
```

La transmisión usa **Selkies, sin VNC ni noVNC**. Cutefish se ejecuta como compositor Wayland anidado en el compositor de Pixelflux, igual que la base ejecuta otros compositores anidados. El parche `patches/remote.patch` añade una salida Wayland a Cutefish: renderiza el escritorio con EGL, entrega dos buffers compartidos al compositor de Webtop y recibe teclado y ratón a través del protocolo Wayland. No necesita un monitor ni acceso a los dispositivos del host.

El modo `--no-drm` original de Cutefish sólo simula salidas para pruebas; por eso no basta con cambiar el comando de arranque de Webtop. Se recompila su compositor para añadir la salida anidada y Crystal Glass, y se compila su aplicación nativa de ajustes; las aplicaciones y bibliotecas proceden del repositorio APT firmado de Cutefish para Debian 13.

### Rueda del ratón y panel táctil

El puente conserva el origen de los eventos Wayland: los pasos de rueda se entregan como rueda y el desplazamiento preciso del panel táctil se mantiene como tal. Los datos de ambos ejes se agrupan hasta `wl_pointer.frame`, en lugar de enviarlos como gestos independientes. El fin del gesto se transmite una sola vez.

El adaptador `src/core/remote_scroll.h`, incluido en `patches/remote.patch`, prioriza `axis_value120` para conservar fracciones de paso en ruedas de alta resolución y utiliza `axis_discrete` cuando el compositor exterior no ofrece ese evento. Evita sumar dos veces el delta continuo y los pasos que describen el mismo movimiento. Esto corrige la clasificación anterior, que trataba toda rueda como panel táctil e ignoraba sus pasos.

Chromium y Chrome tienen además un comportamiento propio: su ruta Wayland aplica una conversión heredada de ×12 a los eventos precisos. Selkies puede enviar movimientos de rueda de alta precisión por esa ruta, lo que provocaba saltos sólo en el navegador. Los lanzadores activan `WaylandUnscaledTouchpadScrolling` con `scroll_scaling_factor=1.0`: un movimiento preciso de 12 píxeles conserva sus 12 píxeles y los pasos normales de rueda mantienen su comportamiento. Se ha comprobado en Chromium y Chrome PA; el ajuste se aplica al abrir cada navegador y no cambia el scroll de las otras aplicaciones. Referencia: [implementación de Wayland de Chromium](https://github.com/chromium/chromium/blob/main/ui/ozone/platform/wayland/host/wayland_pointer.cc) y [parámetros de la función](https://github.com/chromium/chromium/blob/main/ui/ozone/common/features.cc).

## Configuración

Edita `.env` antes de ejecutar `docker compose up -d`:

| Variable | Valor inicial | Uso |
| --- | --- | --- |
| `WEBTOP_BIND` | `0.0.0.0` | Todas las interfaces IPv4 del host |
| `WEBTOP_PORT` | `3001` | Puerto HTTPS del host |
| `PUID`, `PGID` | `1000` | Identidad para los archivos del perfil |
| `TZ` | `Europe/Madrid` | Zona horaria |
| `BUILD_JOBS` | `4` | Paralelismo al compilar |

`docker-compose.yml` desactiva explícitamente la autenticación (`PASSWORD` vacía y `SELKIES_ENABLE_BASIC_AUTH=false`). Para limitar el acceso al propio host, configura `WEBTOP_BIND=127.0.0.1`. Los equipos de la red comparten la misma sesión y el mismo perfil.

## Alcance actual

- **Resolución automática real**: Selkies adapta su salida al navegador y Cutefish actualiza su pantalla Wayland, buffers, geometría del escritorio y aplicaciones. Funciona al redimensionar la ventana o pasar de horizontal a vertical, con objetivo de **60 fps**. El renderizado está limitado a 320–8192 píxeles de ancho y 240–8192 de alto; fuera de ese rango se escala al área disponible.
- La salida EGL conserva los píxeles entre fotogramas y repinta las regiones que cambian, evitando redibujar todo el escritorio al mover el cursor.
- El compositor renderiza en cada ciclo de su reloj de 60 Hz y `SELKIES_FRAMERATE=60-60` fija la transmisión de Selkies a 60 FPS. La frecuencia efectiva depende de la carga, la resolución y la capacidad del cliente y la red.
- `SELKIES_MANUAL_RESOLUTION=false` y dimensiones manuales a cero permiten el ajuste automático. En una sesión compartida, el tamaño lo determina el cliente que Selkies toma como principal.
- Renderizado por software por defecto, sin GPU, dispositivos del host ni `privileged`.
- Aplicaciones incluidas: Chromium, archivos, ajustes, terminal, calculadora, editor, vista previa y monitor del sistema.
- Xwayland sólo se utiliza para aplicaciones antiguas dentro de Cutefish; la salida hacia Webtop es Wayland.
- El audio usa el servidor PulseAudio de la base de Webtop. El portapapeles entre navegador y la sesión Wayland interna todavía no está conectado.
- Las funciones que requieren hardware físico, logind o un sistema completo (suspender el host, gestionar discos, Bluetooth, etc.) no equivalen a una instalación de Cutefish en una máquina física.
- Base Selkies y revisión del compositor fijadas en `Dockerfile`. Los paquetes APT de Cutefish son del canal `trixie-nightly`, por lo que sus versiones pueden variar entre reconstrucciones.

## Chromium

Chromium está preinstalado en la imagen y aparece en el menú de aplicaciones. Se abre también con `chromium` desde el terminal. `/etc/chromium.d/webtop` añade automáticamente `--ozone-platform=wayland`, `--no-first-run` y `--no-sandbox` a ambos modos de arranque.

Al iniciar la sesión se eliminan los enlaces de bloqueo obsoletos de Chromium cuando no hay ningún proceso suyo activo. Así el perfil persistente puede abrirse después de recrear el contenedor, conservando favoritos, historial y preferencias.

El argumento `--no-sandbox` resuelve el fallo `No usable sandbox` y `Failed to move to new namespace` con los permisos normales de este contenedor. **Desactiva el sandbox interno de Chromium**; el contenedor conserva sus restricciones de Docker y no necesita `privileged` ni capacidades adicionales. Este patrón de ejecución se utiliza en las [imágenes personalizadas de Selkies](https://docs.linuxserver.io/selkies/developer-guide/building-images/).

## Aplicaciones proot del panel de Selkies

Puedes instalar aplicaciones desde el apartado **Aplicaciones** de la interfaz web. El adaptador `docker/selkies-proot` corrige el error `can't open display`: el lanzador original buscaba sockets `wayland-*`, mientras que la sesión de Cutefish utiliza `cutefish-0`. El adaptador carga el entorno de Selkies y dirige el terminal del instalador a la sesión de Cutefish.

También puedes ejecutar desde el terminal del escritorio:

```bash
selkies-proot install chrome
selkies-proot run chrome
selkies-proot list
selkies-proot check
```

Las operaciones de instalación, actualización y desinstalación siguen usando el script original de Selkies y `proot-apps`. `check` comprueba que proot puede ejecutarse con las restricciones del contenedor; esta integración no añade capacidades ni cambia la configuración de seguridad de Docker.

Para el paquete estándar **Chrome PA**, el adaptador añade `--ozone-platform=wayland` a su lanzador conocido, que ya incluye `--no-sandbox`. También activa la corrección del scroll preciso indicada arriba. Estos ajustes los utilizan el acceso del menú y el comando generado por el instalador. La adaptación se aplica a las instalaciones existentes al arrancar la sesión y se repite después de instalar o actualizar desde Selkies. No modifica otros lanzadores personalizados.

Las aplicaciones descargadas se guardan en `/config/proot-apps`, sus comandos en `/config/.local/bin` y sus entradas de menú en `/config/.local/share/applications`. Todo ello permanece en el volumen `cutefish-config` cuando se recrea el contenedor. Chrome PA es una aplicación proot independiente del Chromium preinstalado en la imagen; se ha comprobado su instalación y arranque gráfico.

## Fuentes

- [Webtop](https://github.com/linuxserver/docker-webtop)
- [Base oficial Selkies](https://github.com/linuxserver/docker-baseimage-selkies)
- [Arquitectura de Cutefish](https://cutefish.org/docs/architecture/)
- [Paquetes de Cutefish](https://github.com/cutefishos/packaging)

Es una integración experimental independiente; no es una imagen oficial de LinuxServer.io ni de Cutefish. Las licencias originales de los componentes se conservan en sus paquetes. El código nuevo de los parches y de Crystal Glass se distribuye bajo BSD-3-Clause, en `LICENSE`.

## Prueba de interacción

Con la imagen en marcha, `tests/browser-smoke.cjs` abre Selkies en Chromium, pulsa el terminal y escribe una orden con comillas, barras y redirección; comprueba el archivo resultante dentro del contenedor. Requiere el paquete Node `playwright` y su Chromium. Usa el dock predeterminado; guarda una captura en `.work/browser-smoke.png`.

```bash
npm install --prefix .work/browser playwright
.work/browser/node_modules/.bin/playwright install chromium
PLAYWRIGHT_MODULE=../.work/browser/node_modules/playwright node tests/browser-smoke.cjs
```

`tests/browser-resize.cjs` comprueba acceso anónimo y compara el tamaño del vídeo con el modo Wayland que ven las aplicaciones, en horizontal, vertical y Full HD. El pequeño cliente C consulta `wl_output`, por lo que verifica que cambia la resolución interna y no sólo la escala visual.

```bash
cc tests/wayland-size.c -o .work/wayland-size $(pkg-config --cflags --libs wayland-client)
docker compose cp .work/wayland-size cutefish:/tmp/webtop-output-size
PLAYWRIGHT_MODULE=../.work/browser/node_modules/playwright node tests/browser-resize.cjs
```

Para verificar Chromium, `tests/chromium-smoke.py` abre una instancia gráfica con un perfil temporal, comprueba los argumentos añadidos automáticamente y carga una página de prueba mediante su interfaz local de depuración. Cierra esa instancia y elimina el perfil al terminar:

```bash
docker compose exec -T -u abc \
  -e XDG_RUNTIME_DIR=/config/.XDG -e WAYLAND_DISPLAY=cutefish-0 \
  cutefish /lsiopy/bin/python3 - < tests/chromium-smoke.py
```

Para repetir la prueba gráfica con Chrome PA una vez instalado, sin pasar manualmente el entorno Wayland:

```bash
docker compose exec -T -u abc cutefish /lsiopy/bin/python3 - --proot \
  < tests/chromium-smoke.py
```

Para consultar la frecuencia real del compositor, `tests/render-stats.py` lee cinco muestras de `OutputStats` en el bus de sesión. `target=60` es el objetivo y `rendered` cuenta los fotogramas que Cutefish realmente compone y entrega a Pixelflux por segundo:

```bash
docker compose exec -T -u abc cutefish python3 - < tests/render-stats.py
```

Para verificar la rueda y el panel táctil:

```bash
# Prueba del adaptador; requiere c++ con soporte C++20.
python3 tests/scroll-events.py
# Prueba de extremo a extremo con el contenedor en marcha.
docker compose exec -T -u abc \
  -e XDG_RUNTIME_DIR=/config/.XDG -e WAYLAND_DISPLAY=cutefish-0 \
  cutefish /lsiopy/bin/python3 - < tests/scroll-integration.py
```

La misma prueba de scroll puede ejecutarse con Chrome PA ya instalado:

```bash
docker compose exec -T -u abc \
  -e XDG_RUNTIME_DIR=/config/.XDG -e WAYLAND_DISPLAY=cutefish-0 \
  cutefish /lsiopy/bin/python3 - --proot < tests/scroll-integration.py
```
