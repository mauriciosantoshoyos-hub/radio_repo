/// @file check.hpp
/// @brief A tiny test harness: each test is a named function that records failed checks.
#pragma once

#include <cmath>
#include <cstdio>
#include <functional>
#include <string>
#include <vector>

namespace aerial::test {

/// Collects failures for one test.
struct Ctx {
    std::string name;
    int failures = 0;
};

/// One registered test.
struct Test {
    std::string name;
    std::function<void(Ctx&)> run;
};

using Suite = std::vector<Test>;

inline void report(Ctx& c, bool ok, const char* expr, const char* file, int line) {
    if (ok) return;
    ++c.failures;
    std::fprintf(stderr, "  FAIL %s: %s (%s:%d)\n", c.name.c_str(), expr, file, line);
}

}  // namespace aerial::test

#define CHECK(ctx, expr) ::aerial::test::report((ctx), static_cast<bool>(expr), #expr, __FILE__, __LINE__)
#define CHECK_NEAR(ctx, a, b, tol) \
    ::aerial::test::report((ctx), std::fabs(static_cast<double>(a) - static_cast<double>(b)) <= (tol), \
                           #a " ~= " #b, __FILE__, __LINE__)
