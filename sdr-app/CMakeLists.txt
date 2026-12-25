cmake_minimum_required(VERSION 3.20)
project(aerial VERSION 1.0.0 LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()

option(AERIAL_BUILD_APP "Build the desktop app (needs GLFW and OpenGL)" ON)
option(AERIAL_BUILD_TESTS "Build the tests" ON)
option(AERIAL_WERROR "Treat warnings as errors in Aerial's own code" ON)

find_package(PkgConfig REQUIRED)
find_package(nlohmann_json 3 QUIET)
if(NOT nlohmann_json_FOUND)
  pkg_check_modules(NLOHMANN REQUIRED IMPORTED_TARGET nlohmann_json)
endif()

set(AERIAL_WARNINGS -Wall -Wextra -Wpedantic -Wshadow -Wconversion -Wno-sign-conversion)
if(AERIAL_WERROR)
  list(APPEND AERIAL_WARNINGS -Werror)
endif()

# ---- Pure core -------------------------------------------------------------
add_library(aerial_core STATIC
  src/core/bands.cpp src/core/bookmarks.cpp src/core/chain.cpp src/core/colormap.cpp
  src/core/demod.cpp src/core/dsp.cpp src/core/fft.cpp src/core/freq.cpp src/core/freqslider.cpp src/core/logplan.cpp
  src/core/modes.cpp src/core/naming.cpp src/core/outputs.cpp src/core/rds.cpp src/core/scanner.cpp src/core/settings.cpp
  src/core/simulator.cpp src/core/spectrum.cpp src/core/squelch.cpp src/core/view.cpp src/core/wav.cpp)
target_include_directories(aerial_core PUBLIC src/core)
target_compile_options(aerial_core PRIVATE ${AERIAL_WARNINGS})
if(nlohmann_json_FOUND)
  target_link_libraries(aerial_core PUBLIC nlohmann_json::nlohmann_json)
else()
  target_link_libraries(aerial_core PUBLIC PkgConfig::NLOHMANN)
endif()

# ---- Shell (device, audio, files, logger, engine) --------------------------
pkg_check_modules(RTLSDR QUIET IMPORTED_TARGET librtlsdr)
pkg_check_modules(PULSE QUIET IMPORTED_TARGET libpulse-simple libpulse)
find_package(Threads REQUIRED)
add_library(aerial_shell STATIC
  src/shell/audio_pulse.cpp src/shell/device_rtlsdr.cpp src/shell/device_sim.cpp src/shell/engine.cpp
  src/shell/files.cpp src/shell/logger.cpp src/shell/recorder.cpp)
target_include_directories(aerial_shell PUBLIC src/shell)
target_link_libraries(aerial_shell PUBLIC aerial_core Threads::Threads)
target_compile_options(aerial_shell PRIVATE ${AERIAL_WARNINGS})
if(RTLSDR_FOUND)
  target_compile_definitions(aerial_shell PRIVATE AERIAL_HAVE_RTLSDR)
  target_link_libraries(aerial_shell PRIVATE PkgConfig::RTLSDR)
  include(CheckSymbolExists)
  set(CMAKE_REQUIRED_INCLUDES ${RTLSDR_INCLUDE_DIRS})
  set(CMAKE_REQUIRED_LIBRARIES ${RTLSDR_LINK_LIBRARIES})
  check_symbol_exists(rtlsdr_set_bias_tee "rtl-sdr.h" AERIAL_HAVE_BIAS_TEE)
  if(AERIAL_HAVE_BIAS_TEE)
    target_compile_definitions(aerial_shell PRIVATE AERIAL_HAVE_BIAS_TEE)
  endif()
  message(STATUS "Aerial: RTL-SDR support on")
else()
  message(WARNING "Aerial: librtlsdr not found; only the Simulated Device will work")
endif()
if(PULSE_FOUND)
  target_compile_definitions(aerial_shell PRIVATE AERIAL_HAVE_PULSE)
  target_link_libraries(aerial_shell PRIVATE PkgConfig::PULSE)
else()
  message(WARNING "Aerial: libpulse not found; there will be no sound")
endif()

# ---- Desktop app -----------------------------------------------------------
if(AERIAL_BUILD_APP)
  find_package(glfw3 3.3 QUIET)
  if(NOT glfw3_FOUND)
    pkg_check_modules(GLFW REQUIRED IMPORTED_TARGET glfw3)
  endif()
  add_executable(binary_to_compressed_c tools/binary_to_compressed_c.cpp)
  set(FONT_DIR ${CMAKE_CURRENT_SOURCE_DIR}/third_party/fonts)
  add_custom_command(OUTPUT ${CMAKE_CURRENT_BINARY_DIR}/roboto.inc
    COMMAND binary_to_compressed_c -u8 ${FONT_DIR}/Roboto-Medium.ttf roboto > ${CMAKE_CURRENT_BINARY_DIR}/roboto.inc
    DEPENDS binary_to_compressed_c ${FONT_DIR}/Roboto-Medium.ttf)
  add_custom_command(OUTPUT ${CMAKE_CURRENT_BINARY_DIR}/cousine.inc
    COMMAND binary_to_compressed_c -u8 ${FONT_DIR}/Cousine-Regular.ttf cousine > ${CMAKE_CURRENT_BINARY_DIR}/cousine.inc
    DEPENDS binary_to_compressed_c ${FONT_DIR}/Cousine-Regular.ttf)

  set(IMGUI_DIR third_party/imgui)
  add_library(imgui STATIC
    ${IMGUI_DIR}/imgui.cpp ${IMGUI_DIR}/imgui_draw.cpp ${IMGUI_DIR}/imgui_tables.cpp ${IMGUI_DIR}/imgui_widgets.cpp
    ${IMGUI_DIR}/backends/imgui_impl_glfw.cpp ${IMGUI_DIR}/backends/imgui_impl_opengl3.cpp)
  target_include_directories(imgui SYSTEM PUBLIC ${IMGUI_DIR})
  # The hooks only run during `aerial --check-ids` (src/ui/idcheck.cpp); otherwise they cost one flag test per item.
  target_compile_definitions(imgui PUBLIC IMGUI_ENABLE_TEST_ENGINE)
  if(glfw3_FOUND)
    target_link_libraries(imgui PUBLIC glfw ${CMAKE_DL_LIBS})
  else()
    target_link_libraries(imgui PUBLIC PkgConfig::GLFW ${CMAKE_DL_LIBS})
  endif()

  add_executable(aerial
    src/ui/main.cpp src/ui/app.cpp src/ui/freq_slider.cpp src/ui/idcheck.cpp src/ui/panels.cpp src/ui/spectrum_view.cpp src/ui/theme.cpp
    src/ui/waterfall.cpp src/ui/widgets.cpp
    ${CMAKE_CURRENT_BINARY_DIR}/roboto.inc ${CMAKE_CURRENT_BINARY_DIR}/cousine.inc)
  target_include_directories(aerial PRIVATE src/ui ${CMAKE_CURRENT_BINARY_DIR})
  target_link_libraries(aerial PRIVATE aerial_shell imgui)
  target_compile_options(aerial PRIVATE ${AERIAL_WARNINGS})

  include(GNUInstallDirs)
  install(TARGETS aerial RUNTIME DESTINATION ${CMAKE_INSTALL_BINDIR})
  install(FILES aerial.desktop DESTINATION ${CMAKE_INSTALL_DATADIR}/applications)
  install(FILES aerial.svg DESTINATION ${CMAKE_INSTALL_DATADIR}/icons/hicolor/scalable/apps)
endif()

# ---- Tests -----------------------------------------------------------------
if(AERIAL_BUILD_TESTS)
  enable_testing()
  add_executable(aerial_tests
    tests/main.cpp tests/test_freq.cpp tests/test_dsp.cpp tests/test_demod.cpp tests/test_rds.cpp
    tests/test_model.cpp tests/test_files.cpp tests/test_chain.cpp tests/test_shell.cpp
    tests/test_slider.cpp)
  target_link_libraries(aerial_tests PRIVATE aerial_core aerial_shell)
  target_compile_options(aerial_tests PRIVATE ${AERIAL_WARNINGS})
  add_test(NAME aerial_tests COMMAND aerial_tests)
endif()
