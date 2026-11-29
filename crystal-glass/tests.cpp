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
        check(!s.update("{\"backgroundOnly\":5}"), "selective mode boolean validation");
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
        check(node->selectiveGlass() && child->selectiveGlass(), "selective default and subsurface inheritance");
        revision = node->revision();
        surface->damage({1,1,1,1}); surface->commit();
        check(node->revision() > revision, "neighbour sampling invalidates entire surface on damage");
        check(s.update("{\"backgroundOnly\":false}"), "uniform mode switch");
        check(!node->selectiveGlass() && !child->selectiveGlass(), "live selective mode disable");
        check(s.update("{\"backgroundOnly\":true}"), "selective mode switch");
        check(node->selectiveGlass(), "live selective mode enable");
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
        // A flat neutral background alongside colour and greyscale detail.
        for (int y = 0; y < 64; ++y) for (int x = 0; x < 64; ++x) {
            auto *p = pixels.data() + (y * 64 + x) * 4;
            if (x >= 4 && x < 24 && y >= 4 && y < 24) {
                p[0] = 255; p[1] = 0; p[2] = 0;
            } else if (x >= 32) {
                p[0] = p[1] = p[2] = ((x / 3 + y / 3) % 2) ? 0 : 255;
            }
        }
        check(renderer->updateTexture(painted.texture(), pixels.data(), 256, render::PixelFormat::Rgba8888),
              "selective test texture upload");
        const auto read = [&](int x, int y) {
            std::array<unsigned char, 4> result;
            glReadPixels(16 + x, 127 - (16 + y), 1, 1, GL_RGBA, GL_UNSIGNED_BYTE, result.data());
            return result;
        };
        renderer->clear({0,0,1,1});
        painted.setForcedGlass({0,0,64,64}, 0, s.glass(), .5f, true);
        painted.render(*renderer);
        auto flat = read(8,50), color = read(14,14), detail = read(45,30);
        check(flat[0] > 100 && flat[0] < 220 && flat[2] > 230, "neutral flat background becomes translucent");
        check(color[0] > 250 && color[1] < 3 && color[2] < 3, "chromatic image pixels remain opaque");
        check(detail[0] < 3 && detail[1] < 3 && detail[2] < 3, "greyscale dark detail remains opaque");
        auto lightDetail = read(48,30);
        check(lightDetail[0] > 240, "greyscale light detail remains protected");
        check(renderer->crystalBackgroundOpacity == 1, "selective shader state does not leak");
        renderer->clear({0,0,1,1});
        painted.setForcedGlass({0,0,64,64}, 0, s.glass(), .5f, false);
        painted.render(*renderer); color = read(14,14);
        check(color[0] > 100 && color[0] < 220 && color[2] > 80, "uniform fallback also fades media");
        renderer->clear({0,0,1,1});
        painted.setForcedGlass({0,0,64,64}, 0, s.glass(), 0, true);
        painted.render(*renderer); color = read(14,14);
        check(painted.alpha() == 0 && painted.contentAlpha() == 1 && !painted.isOpaque(),
              "100 percent background transparency keeps conservative classification");
        check(color[0] > 250 && color[2] < 3, "media visible at 100 percent background transparency");
        renderer->clear({0,0,1,1});
        painted.setAlpha(.5f); painted.render(*renderer); color = read(14,14);
        check(color[0] > 100 && color[0] < 150 && color[2] > 100,
              "client opacity still applies to protected content");
        renderer->endFrame();
        painted.setTexture({}); renderer->releaseTarget(target.get());
        std::cout << "Crystal Glass: configuration, live window policy, damage, subsurfaces and EGL pixels passed\n";
    } catch (const std::exception &e) { std::cerr << e.what() << '\n'; return 1; }
}
