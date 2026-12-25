#include <cstdio>
#include <string>

#include "check.hpp"

namespace aerial::test {
void add_freq_tests(Suite&);
void add_dsp_tests(Suite&);
void add_demod_tests(Suite&);
void add_rds_tests(Suite&);
void add_model_tests(Suite&);
void add_model_tests_tuning(Suite&);
void add_files_tests(Suite&);
void add_chain_tests(Suite&);
void add_shell_tests(Suite&);
void add_slider_tests(Suite&);
}  // namespace aerial::test

int main(int argc, char** argv) {
    using namespace aerial::test;
    Suite suite;
    add_freq_tests(suite);
    add_dsp_tests(suite);
    add_demod_tests(suite);
    add_rds_tests(suite);
    add_model_tests(suite);
    add_model_tests_tuning(suite);
    add_files_tests(suite);
    add_chain_tests(suite);
    add_shell_tests(suite);
    add_slider_tests(suite);
    const std::string filter = argc > 1 ? argv[1] : "";
    int failed = 0, ran = 0;
    for (const Test& t : suite) {
        if (!filter.empty() && t.name.find(filter) == std::string::npos) continue;
        Ctx c{t.name, 0};
        t.run(c);
        ++ran;
        if (c.failures > 0) ++failed;
        std::printf("%s %s\n", c.failures > 0 ? "FAIL" : "ok  ", t.name.c_str());
    }
    std::printf("\n%d tests, %d failed\n", ran, failed);
    return failed == 0 ? 0 : 1;
}
