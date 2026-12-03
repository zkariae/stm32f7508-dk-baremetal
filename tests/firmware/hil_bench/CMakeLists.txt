# SPDX-License-Identifier: MIT
# /*!
# ****************************
# \file       tests/firmware/hil_bench/CMakeLists.txt
# \brief      hil-bench: the HIL protocol firmware of tests/protocol.md, for CMake.
#
# \author     Z. BEN-AKKA
# \version    1.0
# \date       02/12/2026
#
# \details
#   The protocol modules and headers of this folder, with the delay,
#   framebuffer, font, GPIO, I2C, LED, LTDC, QSPI, RCC, text, touch and UART
#   drivers, in internal flash. hil_build.h holds the build ID of the
#   readiness banner: cmake/hil_build_id.cmake writes it before every build
#   of the image, and rewrites it only when the ID changes.
#
# \section hil_bench_cmakelists_version_history Version history
# | Version | Date       | Author      | Description      |
# |:-------:|:----------:|:------------|:-----------------|
# | 1.0     | 02/12/2026 | Z. BEN-AKKA | Initial version. |
# ****************************
# */

set(out ${CMAKE_BINARY_DIR}/hil-bench)

add_image(hil-bench
  SOURCES  main.c reset_cause.c line.c protocol.c dispatch.c commands.c lcd_commands.c touch_commands.c
  MODULES  delay fb font gpio i2c led ltdc qspi rcc text touch uart
  INCLUDES inc ${out})

# protocol.md section 4.1: run at every build, before any hil-bench object.
# git finds the repository from this folder, and git diff covers the whole tree.
add_custom_target(hil-bench-build-id
  COMMAND ${CMAKE_COMMAND} -DREPO=${CMAKE_CURRENT_SOURCE_DIR} -DOUT=${out}/hil_build.h
          -P ${CMAKE_SOURCE_DIR}/cmake/hil_build_id.cmake
  BYPRODUCTS ${out}/hil_build.h
  VERBATIM)
add_dependencies(hil-bench-elf hil-bench-build-id)
