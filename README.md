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

## Carpetas y archivos del proyecto

### Raíz del proyecto

| Archivo | Función |
| --- | --- |
| `Dockerfile` | Construye la imagen por etapas: instala Cutefish sobre la base Selkies, descarga la revisión fijada de su compositor, aplica el parche, lo compila y prepara la imagen final con Chromium. |
| `docker-compose.yml` | Define el servicio, la construcción de la imagen, el puerto HTTPS, el acceso desde la red sin contraseña, la resolución automática, el volumen persistente y la política de reinicio. |
| `.env.example` | Plantilla opcional con dirección de escucha, puerto, zona horaria, UID/GID y número de tareas de compilación. |
| `.env` | Configuración local que Docker Compose lee automáticamente para sustituir los valores de la plantilla. No se incluye en Git ni se envía a la construcción de la imagen. |
| `.dockerignore` | Excluye del contexto de construcción los archivos locales, `.work/`, las pruebas, los registros y otros archivos que la imagen no necesita. |
| `.gitignore` | Evita añadir a Git la configuración local, archivos temporales, registros y posibles datos de usuario. |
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
| `remote.patch` | Parche de código fuente aplicado con `git apply` antes de compilar Cutefish. Añade la salida Wayland anidada hacia Pixelflux, renderizado EGL sin monitor físico, buffers compartidos, entrada de teclado y ratón, importación del mapa de teclas y cambios de resolución del escritorio. También ajusta CMake y la publicación de la configuración de pantalla para integrar esas funciones. |

El parche contiene las diferencias respecto al código original, incluidos los archivos nuevos `src/core/remote_desktop.cpp`, `src/core/remote_desktop.h` y `src/core/remote_scroll.h`. No es un programa que se ejecute por separado: sus cambios quedan integrados en el binario `cutefish-compositor` de la imagen. La configuración de Chromium se encuentra en `docker/chromium-flags`.

### `scripts/`: utilidades para el equipo anfitrión

| Archivo | Función |
| --- | --- |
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

El modo `--no-drm` original de Cutefish sólo simula salidas para pruebas; por eso no basta con cambiar el comando de arranque de Webtop. Se recompila únicamente su compositor para añadir la salida anidada; las aplicaciones y bibliotecas proceden del repositorio APT firmado de Cutefish para Debian 13.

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

Es una integración experimental independiente; no es una imagen oficial de LinuxServer.io ni de Cutefish. Las licencias originales de los componentes se conservan en sus paquetes. El código nuevo del parche se distribuye bajo BSD-3-Clause, en `LICENSE`.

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
