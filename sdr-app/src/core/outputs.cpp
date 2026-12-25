#include "outputs.hpp"

#include <algorithm>

namespace aerial {

namespace {

const OutputDevice* find(const std::string& name, const std::vector<OutputDevice>& available) {
    const auto it = std::ranges::find(available, name, &OutputDevice::name);
    return it == available.end() ? nullptr : &*it;
}

}  // namespace

OutputChoice choose_output(const std::string& wanted, const std::vector<OutputDevice>& available, bool list_known) {
    if (wanted.empty() || !list_known) return OutputChoice{wanted, false};
    if (find(wanted, available) != nullptr) return OutputChoice{wanted, false};
    return OutputChoice{"", true};
}

std::string output_label(const std::string& wanted, const std::vector<OutputDevice>& available) {
    if (wanted.empty()) return kSystemDefaultOutput;
    if (const OutputDevice* d = find(wanted, available)) return d->description.empty() ? d->name : d->description;
    return wanted + " (not connected)";
}

std::string fallback_notice(const std::string& wanted) {
    return "The sound output " + wanted + " isn't connected, so sound plays through the System default. "
           "It switches back by itself when that output returns.";
}

}  // namespace aerial
