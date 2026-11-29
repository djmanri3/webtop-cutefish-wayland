// SPDX-License-Identifier: BSD-3-Clause
#pragma once
#include <chrono>
#include <map>
#include <string>
#include <vector>
#include "base/geometry.h"
#include "base/region.h"
#include "base/signal.h"
#include "schema.h"
#include "render/crystal_text.h"
namespace cutefish::crystal {
// Ephemeral DOM geometry, never persisted with visual preferences.
class BrowserRegions {
public:
    using Clock = std::chrono::steady_clock;
    static BrowserRegions &instance();
    static bool isChromium(const std::string &applicationId);
    void window(uint64_t id, std::string app, std::string title, base::Size size, bool active = false, base::Rect body = {});
    void remove(uint64_t id);
    bool update(const std::string &json);
    bool clear(const std::string &key);
    void expire(Clock::time_point now = Clock::now());
    base::Region transparent(uint64_t id) const;
    std::string status() const;
    std::vector<render::CrystalTextRun> text(uint64_t id) const;
    base::Signal<uint64_t> changed;
private:
    struct Window {
        std::string app, title, key;
        base::Size size;
        base::Rect body;
        base::Region transparent;
        std::vector<render::CrystalTextRun> text;
        bool ready = false;
        bool active = false;
        Clock::time_point updated;
    };
    std::map<uint64_t, Window> m_windows;
};
}
