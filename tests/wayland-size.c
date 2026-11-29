// Read the current native output mode, independently of the browser's scaling.
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include <wayland-client.h>
static int width, height;
static void geometry(void *d, struct wl_output *o, int32_t x, int32_t y,
    int32_t pw, int32_t ph, int32_t sub, const char *make, const char *model, int32_t transform) {}
static void mode(void *d, struct wl_output *o, uint32_t flags, int32_t w, int32_t h, int32_t refresh) {
    if (flags & WL_OUTPUT_MODE_CURRENT) { width = w; height = h; }
}
static void done(void *d, struct wl_output *o) {}
static void scale(void *d, struct wl_output *o, int32_t factor) {}
static const struct wl_output_listener output_listener = {geometry, mode, done, scale};
static void global(void *d, struct wl_registry *registry, uint32_t id, const char *interface, uint32_t version) {
    if (!strcmp(interface, "wl_output")) {
        struct wl_output *output = wl_registry_bind(registry, id, &wl_output_interface, version < 2 ? version : 2);
        wl_output_add_listener(output, &output_listener, NULL);
    }
}
static void removed(void *d, struct wl_registry *r, uint32_t id) {}
int main(void) {
    struct wl_display *display = wl_display_connect(NULL);
    if (!display) return 1;
    struct wl_registry *registry = wl_display_get_registry(display);
    const struct wl_registry_listener listener = {global, removed};
    wl_registry_add_listener(registry, &listener, NULL);
    if (wl_display_roundtrip(display) < 0 || wl_display_roundtrip(display) < 0) return 2;
    printf("%d %d\n", width, height);
    wl_registry_destroy(registry);
    wl_display_disconnect(display);
    return width > 0 && height > 0 ? 0 : 3;
}
