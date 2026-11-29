// SPDX-License-Identifier: BSD-3-Clause
#include "settings.h"
#include "base/event_loop.h"
#include "scene/scene.h"
#include "scene/surface_node.h"
#include "render/egl_renderer.h"
#include "compositor/compositor.h"
#include "compositor/surface.h"
#include "compositor/shm_pool.h"
#include "wm/window_manager.h"
#include "wm/window.h"
#include "wm/window_visual_controller.h"
#include <GLES3/gl3.h>
#include <sys/mman.h>
#include <unistd.h>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>

using namespace cutefish;
static void check(bool value, const char *what) { if (!value) throw std::runtime_error(what); }
int main(int argc, char **argv) {
    base::EventLoop loop;
    auto &s = crystal::Settings::instance();
    if (argc > 1 && std::string(argv[1]) == "--serve") {
        crystal::Service service; check(service.publish(), "D-Bus publish");
        std::cout << "READY" << std::endl;
        return loop.run();
    }
    try {
        if (argc > 1 && std::string(argv[1]) == "--check-defaults") {
            check(s.values() == crystal::defaults(), "missing/corrupt config fallback"); return 0;
        }
        check(s.reset(), "reset");
        check(!s.update("{broken"), "reject invalid JSON");
        for (const auto &p : crystal::parameters) {
            for (double value : {-1., 101.})
                check(!s.update(crystal::Value::object({{p.key, value}}).serialize()), "range validation");
            check(s.update(crystal::Value::object({{p.key, 0}}).serialize()), "zero accepted");
            check(s.update(crystal::Value::object({{p.key, 100}}).serialize()), "100 accepted");
        }
        check(!s.update("{\"blur\":true}"), "wrong type");
        check(!s.update("{\"bogus\":1}"), "unknown key");
        check(!s.update("{\"excludedApplications\":[12]}"), "invalid IDs");
        check(s.reset(), "defaults restored");
        scene::Scene scene; scene.setSize({128, 128});
        compositor::Compositor compositor(scene.root());
        wm::WindowManager manager(&compositor, nullptr);
        manager.setOutputBounds({0, 0, 128, 128});
        auto surface = compositor.createSurface();
        int fd = memfd_create("crystal-test", MFD_CLOEXEC);
        check(fd >= 0 && ftruncate(fd, 64 * 64 * 4) == 0, "shm");
        auto pool = compositor::ShmPool::create(fd, 64 * 64 * 4);
        auto buffer = pool->createBuffer({64,64}, 0, 256, render::PixelFormat::Rgba8888, nullptr);
        surface->attach(buffer, {}); surface->damage({0,0,64,64}); surface->commit();
        auto *window = manager.createWindow(surface.get(), {.requestedSize = {64,64}});
        auto *node = surface->node();
        check(node->forcedGlass(), "new normal window forced glass");
        check(node->glass().enabled && node->alpha() == .75f, "default material and alpha");
        node->setBackgroundBlur({1,1,10,10}, 2, {});
        check(node->backgroundBlurRect() == base::Rect(0,0,64,64), "custom overrides native blur");
        node->setOpaque(true); check(!node->isOpaque(), "custom alpha blocks opaque classification");
        node->setAlpha(.8f); check(std::abs(node->alpha() - .6f) < .001f, "client alpha multiplied");
        node->setAlpha(1);
        auto *child = static_cast<scene::SurfaceNode *>(node->addChild(std::make_unique<scene::SurfaceNode>()));
        child->setOpaque(true);
        check(child->alpha() == .75f && !child->isOpaque(), "subsurface transparency");
        auto revision = node->revision();
        check(s.update("{\"transparency\":50,\"rounding\":80}"), "live update");
        check(node->revision() > revision && node->alpha() == .5f, "existing window damage");
        check(wm::WindowVisualController::evaluate(*window).shape.radius == 32, "live corner radius");
        window->setApplicationId("test.App");
        check(s.update("{\"excludedApplications\":[\"test.App\"]}"), "exclusion");
        check(!node->forcedGlass() && node->alpha() == 1, "live exclusion restores alpha");
        check(node->backgroundBlurRect() == base::Rect(1,1,10,10), "native blur restored");
        window->setApplicationId("other.App"); check(node->forcedGlass(), "app ID change");
        for (auto role : {wm::WindowRole::Desktop, wm::WindowRole::Dock, wm::WindowRole::Panel,
                           wm::WindowRole::Notification, wm::WindowRole::Picker}) {
            window->setRole(role); check(!node->forcedGlass(), "excluded shell role");
        }
        window->setRole(wm::WindowRole::Normal); check(node->forcedGlass(), "normal role restored");
        window->setFullscreen(true); check(!node->forcedGlass(), "fullscreen excluded");
        window->setFullscreen(false); check(node->forcedGlass(), "fullscreen exit restores effect");
        check(s.update("{\"enabled\":false}"), "disable");
        check(!node->forcedGlass() && node->alpha() == 1 && child->alpha() == 1, "disable restores opacity");
        node->setOpaque(true); check(node->isOpaque(), "opaque classification after disable");
        check(s.reset(), "reset updates existing windows"); check(node->forcedGlass(), "reset live");
        check(s.update("{\"material\":false}"), "plain blur switch");
        check(node->forcedGlass() && !node->glass().enabled, "plain blur retains custom priority");
        auto smaller = pool->createBuffer({32,32}, 0, 128, render::PixelFormat::Rgba8888, nullptr);
        surface->attach(smaller, {}); surface->damage({0,0,32,32}); surface->commit();
        check(node->backgroundBlurRect() == base::Rect(0,0,32,32), "geometry commit updates forced rect");
        auto popupSurface = compositor.createSurface();
        popupSurface->attach(smaller, {}); popupSurface->commit();
        auto *popup = manager.createWindow(popupSurface.get(), {.type = wm::WindowType::Popup, .requestedSize = {32,32}});
        check(!popupSurface->node()->forcedGlass(), "popup excluded");
        manager.destroyWindow(popup);
        auto futureSurface = compositor.createSurface();
        futureSurface->attach(smaller, {}); futureSurface->commit();
        auto *future = manager.createWindow(futureSurface.get(), {.requestedSize = {32,32}});
        check(futureSurface->node()->forcedGlass() && !futureSurface->node()->glass().enabled,
              "future windows inherit current settings");
        manager.destroyWindow(future);
        check(s.reset(), "restore material before pixels");
        // Pixel check uses the exact surfaceless EGL path retained by remote.patch.
        auto renderer = render::EglRenderer::createSurfaceless(); check(bool(renderer), "surfaceless EGL");
        auto target = render::EglRenderTarget::createPbuffer(renderer->eglDisplay(), renderer->eglConfig(), {128,128});
        check(bool(target), "pbuffer");
        render::OutputRenderContext context;
        context.outputId = "test"; context.logicalViewport = {0,0,128,128}; context.nativeTargetSize = {128,128};
        renderer->setOutputContext(context);
        check(renderer->beginFrame(target.get()), "begin frame");
        renderer->clear({0,0,1,1});
        std::vector<unsigned char> pixels(64 * 64 * 4, 255);
        auto texture = renderer->createTexture({64,64}, pixels.data(), 256, render::PixelFormat::Rgba8888);
        scene::SurfaceNode painted;
        painted.setGeometry({16,16,64,64}); painted.setTexture(std::move(texture)); painted.setOpaque(true);
        painted.setForcedGlass({0,0,64,64}, 0, s.glass(), .5f);
        painted.render(*renderer);
        unsigned char pixel[4]; glReadPixels(40, 128-40, 1, 1, GL_RGBA, GL_UNSIGNED_BYTE, pixel);
        check(pixel[0] > 100 && pixel[0] < 220 && pixel[2] > 230, "opaque client visibly transparent over native glass");
        renderer->endFrame();
        painted.setTexture({}); renderer->releaseTarget(target.get());
        std::cout << "Crystal Glass: configuration, live window policy, damage, subsurfaces and EGL pixels passed\n";
    } catch (const std::exception &e) { std::cerr << e.what() << '\n'; return 1; }
}
