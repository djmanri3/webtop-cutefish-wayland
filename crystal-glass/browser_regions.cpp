// SPDX-License-Identifier: BSD-3-Clause
#include "browser_regions.h"
#include <algorithm>
#include <cmath>
#include <vector>
namespace cutefish::crystal {
BrowserRegions &BrowserRegions::instance() { static BrowserRegions instance; return instance; }
bool BrowserRegions::isChromium(const std::string &app) {
    return app == "chromium" || app == "chromium-browser" || app == "google-chrome"
        || app == "google-chrome-stable" || app == "chrome" || app.starts_with("chrome-");
}
void BrowserRegions::window(uint64_t id, std::string app, std::string title, base::Size size, bool active, base::Rect body) {
    if (!isChromium(app)) { remove(id); return; }
    if (body.isEmpty()) body = base::Rect(size);
    auto &w = m_windows[id];
    if (w.app != app || w.title != title || w.size != size || w.active != active || w.body != body) {
        w.ready = false; w.key.clear(); w.transparent.clear();
    }
    w.app = std::move(app); w.title = std::move(title); w.size = size; w.active = active; w.body = body;
}
void BrowserRegions::remove(uint64_t id) { m_windows.erase(id); }
bool BrowserRegions::clear(const std::string &key) {
    if (key.empty() || key.size() > 128) return false;
    for (auto &[id, w] : m_windows) if (w.key == key) {
        w.key.clear(); w.ready = false; w.transparent.clear(); changed(id);
    }
    return true;
}
namespace {
bool number(const Value &v, double low, double high) {
    return v.isNumber() && std::isfinite(v.toDouble()) && v.toDouble() >= low && v.toDouble() <= high;
}
bool region(const Value &array, double zoom, int top, const base::Rect &viewport,
            bool protect, base::Region &result) {
    if (!array.isArray() || array.size() > 4096) return false;
    std::vector<base::Rect> rectangles;
    for (const auto &v : array.toArray()) {
        if (!v.isArray() || v.size() != 4 || !number(v[0], -32768, 32768)
            || !number(v[1], -32768, 32768) || !number(v[2], 0, 32768) || !number(v[3], 0, 32768)) return false;
        // Enclose protected content; round backgrounds inward. No filtering
        // outside a reported background, including anti-aliased media edges.
        auto left = protect ? std::floor(v[0].toDouble()*zoom) : std::ceil(v[0].toDouble()*zoom);
        left += viewport.x();
        auto y = (protect ? std::floor(v[1].toDouble()*zoom) : std::ceil(v[1].toDouble()*zoom)) + top;
        auto right = protect ? std::ceil((v[0].toDouble()+v[2].toDouble())*zoom) : std::floor((v[0].toDouble()+v[2].toDouble())*zoom);
        right += viewport.x();
        auto bottom = protect ? std::ceil((v[1].toDouble()+v[3].toDouble())*zoom) : std::floor((v[1].toDouble()+v[3].toDouble())*zoom);
        bottom += top;
        const auto rect = base::Rect(int(left), int(y), std::max(0, int(right-left)),
                                    std::max(0, int(bottom-y))).intersected(viewport);
        if (!rect.isEmpty()) rectangles.push_back(rect);
    }
    result = base::Region::fromRects(rectangles);
    return true;
}
}
bool BrowserRegions::update(const std::string &json) {
    if (json.size() > 1024*1024) return false;
    const auto parsed = Value::parse(json);
    if (!parsed || !parsed->isObject()) return false;
    const auto &v = *parsed;
    const auto key = v["key"].toString(), title = v["title"].toString();
    if (key.empty() || key.size() > 128 || title.empty() || title.size() > 4096) return false;
    auto reject = [&] { clear(key); return false; };
    const double nowMs = std::chrono::duration<double, std::milli>(std::chrono::system_clock::now().time_since_epoch()).count();
    if (!number(v["capturedAt"], nowMs-500, nowMs+50) || !v["focused"].isBool()) return reject();
    if (!number(v["zoom"], .25, 5) || !number(v["width"], 1, 16384)
        || !number(v["height"], 1, 16384) || !number(v["outerWidth"], 1, 32768)
        || !number(v["outerHeight"], 1, 32768)) return reject();
    uint64_t match = 0;
    for (const auto &[id, w] : m_windows) {
        if (w.title == title || w.title == title + " - Chromium" || w.title == title + " - Google Chrome") {
            if (match) return reject(); // Duplicate titles are ambiguous on Wayland.
            match = id;
        }
    }
    if (!match) return reject();
    auto &w = m_windows.at(match);
    if (w.active != v["focused"].toBool()) return reject();
    const double zoom = v["zoom"].toDouble();
    const int width = int(std::lround(v["width"].toDouble()*zoom));
    const int height = int(std::lround(v["height"].toDouble()*zoom));
    const int top = w.body.y() + w.body.height() - height;
    // Side panels, pinch zoom, stale resizes and unusual browser chrome fail closed.
    if (w.body.width() < width || w.body.width()-width > 24 || top < w.body.y() || top-w.body.y() > 240
        || std::abs(w.size.width()-v["outerWidth"].toDouble()) > 32
        || std::abs(w.size.height()-v["outerHeight"].toDouble()) > 64) return reject();
    const base::Rect viewport(w.body.x(), top, width, height);
    base::Region backgrounds, protectedContent;
    if (!region(v["backgrounds"], zoom, top, viewport, false, backgrounds)
        || !region(v["protected"], zoom, top, viewport, true, protectedContent)) return reject();
    auto allowed = backgrounds - protectedContent;
    if (allowed.rectCount() > 4096) return reject();
    if (key != w.key) clear(key); // A key can only own one window.
    const bool modified = !w.ready || w.key != key || w.transparent != allowed;
    w.key = key; w.transparent = std::move(allowed); w.ready = true; w.updated = Clock::now();
    if (modified) changed(match);
    return true;
}
void BrowserRegions::expire(Clock::time_point now) {
    for (auto &[id, w] : m_windows) if (w.ready && now-w.updated > std::chrono::milliseconds(900)) {
        w.ready = false; w.transparent.clear(); changed(id);
    }
}
base::Region BrowserRegions::transparent(uint64_t id) const {
    const auto found = m_windows.find(id);
    if (found == m_windows.end() || !found->second.ready
        || Clock::now()-found->second.updated > std::chrono::milliseconds(900)) return {};
    return found->second.transparent;
}
std::string BrowserRegions::status() const {
    int ready = 0, rectangles = 0;
    for (const auto &[id, w] : m_windows) if (w.ready) { ++ready; rectangles += int(w.transparent.rectCount()); }
    return Value::object({{"windows", int(m_windows.size())}, {"protected", ready}, {"rectangles", rectangles},
                           {"waiting", int(m_windows.size())-ready}}).serialize();
}
}
