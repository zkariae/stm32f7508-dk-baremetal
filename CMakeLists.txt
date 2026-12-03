# SPDX-License-Identifier: MIT
# /*!
# ****************************
# \file       CMakeLists.txt
# \brief      Build, flash and document the project images for a board, with CMake.
#
# \author     Z. BEN-AKKA
# \version    1.0
# \date       02/12/2026
#
# \details
#   Says what to build: the board, the applications of dev/apps and the two
#   test images of tests/firmware (hil-bench, the HIL protocol firmware, and
#   uart-diag, the UART driver diagnostic), each declared in its own
#   CMakeLists.txt with add_image() and add_group() of cmake/images.cmake.
#   How to build and program the images is the board's: <board>/board.cmake
#   gives the memories and the board_* recipes, <board>/toolchain.cmake the
#   cross tools.
#     cmake --preset stm32f7508-dk                                  configure
#     cmake --build --preset stm32f7508-dk                          every image
#     cmake --build --preset stm32f7508-dk --target 01-blink-flash  build and flash
#     cmake --build --preset stm32f7508-dk --target help            every target
#
# \section root_cmakelists_version_history Version history
# | Version | Date       | Author      | Description      |
# |:-------:|:----------:|:------------|:-----------------|
# | 1.0     | 02/12/2026 | Z. BEN-AKKA | Initial version. |
# ****************************
# */

cmake_minimum_required(VERSION 3.21)

####################################################################
# Board
####################################################################

# Board to build for: a board folder (submodule) at the repository root
set(BOARD stm32f7508-dk CACHE STRING "Board folder at the repository root")
set(board_file ${CMAKE_CURRENT_SOURCE_DIR}/${BOARD}/board.cmake)

if(NOT EXISTS ${board_file})
  message(FATAL_ERROR "${BOARD}/board.cmake not found: run \"git submodule update --init\", or choose a preset")
endif()

# Without a preset, the board's toolchain, never the host compiler
if(NOT CMAKE_TOOLCHAIN_FILE)
  set(CMAKE_TOOLCHAIN_FILE ${CMAKE_CURRENT_SOURCE_DIR}/${BOARD}/toolchain.cmake)
endif()

project(stm32f7508-dk-baremetal LANGUAGES C)

include(${board_file})
include(cmake/images.cmake)

####################################################################
# Images
####################################################################

# Modules of the bootloaders of 07-lcd-logo-xip, 08, 09, 10 and 11
set(BOOT_MODULES boot delay gpio led qspi uart)

add_subdirectory(dev/apps/01-blink)
add_subdirectory(dev/apps/02-clock)
add_subdirectory(dev/apps/03-uart)
add_subdirectory(dev/apps/04-lcd-backlight)
add_subdirectory(dev/apps/05-lcd-init)
add_subdirectory(dev/apps/06-lcd-layer)
add_subdirectory(dev/apps/07-lcd-logo)
add_subdirectory(dev/apps/08-custombootloader)
add_subdirectory(dev/apps/09-securebootloader)
add_subdirectory(dev/apps/10-touch-paint)
add_subdirectory(dev/apps/11-text-console)

# Hardware-in-the-loop bench firmware and UART driver diagnostic
add_subdirectory(tests/firmware/hil_bench)
add_subdirectory(tests/firmware/uart_diag)

####################################################################
# Board and repository targets
####################################################################

board_reset(reset)
board_reset_sw(reset-sw)

# HTML documentation in work/doc/html; work/doc is wiped first
add_custom_target(documentation
  COMMAND ${CMAKE_COMMAND} -E rm -rf work/doc
  COMMAND ${CMAKE_COMMAND} -E make_directory work/doc
  COMMAND doxygen ${BOARD_DIR}/board/scripts/Doxyfile
  COMMAND sh -c "echo \"work/doc/html/index.html ($(wc -l < work/doc/doxygen.warnings) warning lines in work/doc/doxygen.warnings)\""
  WORKING_DIRECTORY ${CMAKE_SOURCE_DIR}
  VERBATIM)

# Format the C sources
add_custom_target(format
  COMMAND bash ${BOARD_DIR}/board/scripts/format_cxx.sh
  WORKING_DIRECTORY ${CMAKE_SOURCE_DIR}
  VERBATIM)
