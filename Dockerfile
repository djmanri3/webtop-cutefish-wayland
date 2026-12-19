# Webtop's official streaming base: Selkies + Pixelflux + s6 + nginx.
ARG WEBTOP_BASE=ghcr.io/linuxserver/baseimage-selkies:debiantrixie@sha256:fd79232cd3b1ce0810ab84494fc0cc79e297981fd42101d74aab673f969574cb
FROM ${WEBTOP_BASE} AS base
ENV DEBIAN_FRONTEND=noninteractive
COPY docker/cutefish.asc /etc/apt/keyrings/cutefish.asc
RUN echo 'deb [signed-by=/etc/apt/keyrings/cutefish.asc] https://download.cutefish.org/debian trixie-nightly main' > /etc/apt/sources.list.d/cutefish.list

FROM base AS builder
ARG COMPOSITOR_REF=1c0a07717e147d625dcd5cc7014a6af329006dcd
ARG BUILD_JOBS=4
RUN apt-get update && apt-get install -y --no-install-recommends \
    cutefish-toolkit cutefish-framework git cmake ninja-build pkg-config build-essential gettext debhelper dpkg-dev \
    libwayland-dev libwayland-bin wayland-protocols libseat-dev libdrm-dev \
    libgbm-dev libegl-dev libgles-dev libxkbcommon-dev libinput-dev libudev-dev \
    libpam0g-dev libpipewire-0.3-dev libspa-0.2-dev libsystemd-dev \
    libharfbuzz-dev libfreetype-dev libfontconfig-dev libicu-dev \
    libxcb1-dev libxcb-composite0-dev libxcb-xfixes0-dev libxcb-shape0-dev libxcb-sync-dev
WORKDIR /src
RUN git init && git remote add origin https://github.com/cutefishos/cutefish-compositor.git \
    && git fetch --depth 1 origin "${COMPOSITOR_REF}" && git checkout --detach FETCH_HEAD
COPY patches /patches
COPY crystal-glass /src/crystal-glass
COPY packaging/debian /src/debian
COPY scripts/build-packages.sh /usr/local/bin/build-packages
COPY scripts/verify-package.sh /usr/local/bin/verify-package
RUN git apply --check /patches/remote.patch && git apply /patches/remote.patch \
    && git apply --check /patches/crystal-glass.patch && git apply /patches/crystal-glass.patch \
    && git apply --check /patches/clipboard-broker.patch && git apply /patches/clipboard-broker.patch \
    && BUILD_JOBS="${BUILD_JOBS}" build-packages

FROM scratch AS packages-amd64
ADD --checksum=sha256:904d7e1b38b8f9d3be88dea7337f7a9078a3875d799ffa1b4802c1fdd2857a96 \
    https://github.com/djmanri3/cutefish-compositor/releases/download/v1.0-crystalglass.23/cutefish-compositor_1.0-1%2Bcrystalglass.23_amd64.deb /cutefish-compositor_1.0-1+crystalglass.23_amd64.deb
ADD --checksum=sha256:d92fd37caf16f4582ef11c12d2ad1d30b2ed1a05586c4ffde7eb8f8d19e93022 \
    https://github.com/djmanri3/cutefish-settings/releases/download/v1.0-display1/cutefish-settings_1.0-display1_amd64.deb /cutefish-settings_1.0-display1_amd64.deb

# The releases only ship amd64 binaries. Keep the native build on arm64.
FROM scratch AS packages-arm64
COPY --from=builder /packages/ /

# Export with: docker build --target packages --output type=local,dest=dist .
FROM packages-${TARGETARCH} AS packages

FROM base
ARG TARGETARCH
RUN --mount=type=bind,from=packages,target=/tmp/packages \
    settings='' && if [ "$TARGETARCH" = arm64 ]; then settings=cutefish-settings; fi \
    && apt-get update && apt-get install -y --no-install-recommends \
       chromium /tmp/packages/*.deb $settings \
       cutefish-core cutefish-filemanager \
       cutefish-terminal cutefish-icon-theme cutefish-wallpapers cutefish-calculator \
       cutefish-text-editor cutefish-preview cutefish-system-monitor \
       xdg-desktop-portal-cutefish xwayland adwaita-icon-theme \
       fonts-inter fonts-noto-core fonts-noto-mono fonts-noto-color-emoji \
       dbus dbus-x11 libegl-mesa0 libgl1-mesa-dri locales procps \
    && sed -i 's/# es_ES.UTF-8 UTF-8/es_ES.UTF-8 UTF-8/' /etc/locale.gen \
    && locale-gen \
    && for deb in /tmp/packages/*.deb; do \
         test "$(dpkg-query -W -f='${Version}' "$(dpkg-deb -f "$deb" Package)")" = "$(dpkg-deb -f "$deb" Version)" || exit 1; \
       done \
    && apt-get purge -y gcc g++ cmake cmake-data make 'gcc-*-linux-gnu' 'g++-*-linux-gnu' \
    && rm -rf /var/lib/apt/lists/*
COPY docker/chromium-flags /etc/chromium.d/webtop
COPY docker/startwm_wayland.sh /defaults/startwm_wayland.sh
COPY docker/healthcheck.sh /usr/local/bin/cutefish-healthcheck
RUN install -d /usr/local/libexec \
    && mv /usr/local/bin/selkies-proot /usr/local/libexec/selkies-proot-upstream \
    && chmod +x /defaults/startwm_wayland.sh /usr/local/bin/cutefish-healthcheck
COPY --chmod=755 docker/selkies-proot /usr/local/bin/selkies-proot
ENV TITLE="Cutefish Webtop" LANG=es_ES.UTF-8 \
    PIXELFLUX_WAYLAND=true CUTEFISH_HOST_WAYLAND=wayland-1 \
    LIBGL_ALWAYS_SOFTWARE=1 SELKIES_DESKTOP=false \
    SELKIES_MANUAL_RESOLUTION=false SELKIES_APP_WAYLAND_DISPLAY=cutefish-0
# The base image owns ENTRYPOINT (/init), auth, audio, ports 3000/3001 and /config.
HEALTHCHECK --interval=15s --timeout=5s --start-period=90s --retries=3 CMD ["/usr/local/bin/cutefish-healthcheck"]
