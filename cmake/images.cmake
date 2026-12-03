# SPDX-License-Identifier: MIT
# /*!
# ****************************
# \file       cmake/images.cmake
# \brief      Images and groups of images for CMake: sources, modules, memory, targets.
#
# \author     Z. BEN-AKKA
# \version    1.1
# \date       03/12/2026
#
# \details
#   Included by the root CMakeLists.txt after the board's board.cmake. Gives
#   the project-wide compiler options and the two functions the
#   CMakeLists.txt of the applications and of the test images call:
#     add_image(<image> SOURCES <file>... [MODULES <module>...]
#               [MEMORY <memory>] [INCLUDES <folder>...])
#     add_group(<app> IMAGES <image>...)
#   How to compile, link and program is the board's: these functions only
#   call its board_* recipes. An image is linked from the board sources, its
#   own sources, then the <module>/<module>.c files of the drivers, in that
#   order. Its outputs are <build>/<image>/<image>.elf, .map and .bin.
#
# \section images_cmake_version_history Version history
# | Version | Date       | Author      | Description      |
# |:-------:|:----------:|:------------|:-----------------|
# | 1.0     | 02/12/2026 | Z. BEN-AKKA | Initial version. |
# | 1.1     | 03/12/2026 | Z. BEN-AKKA | Comment without the Makefile. |
# ****************************
# */

include_guard(GLOBAL)

# Project-wide compiler options, added to the board's (CPU, -I for mcu.h and
# board.h): warnings, optimisation, debug information, and the drivers
set(PROJECT_COMPILE_OPTIONS -Wall -Wextra -O2 -g3)
set(PROJECT_COMMON          ${BOARD_DIR}/board/common)

# One image: an ELF target <image>-elf, its binary built by target <image>
# (part of all), and the targets <image>-flash, -size, -disasm, -sections,
# plus <image>-dfu when its memory can be programmed over DFU. Relative
# SOURCES are taken from the folder of the calling CMakeLists.txt.
function(add_image image)
  cmake_parse_arguments(PARSE_ARGV 1 ARG "" "MEMORY" "SOURCES;MODULES;INCLUDES")
  if(NOT ARG_SOURCES)
    message(FATAL_ERROR "add_image(${image}): no SOURCES")
  endif()
  if(NOT ARG_MEMORY)
    set(ARG_MEMORY ${BOARD_DEFAULT_MEMORY})
  endif()

  set(modules "")
  foreach(module IN LISTS ARG_MODULES)
    set(file ${PROJECT_COMMON}/${module}/${module}.c)
    if(NOT EXISTS ${file})
      message(FATAL_ERROR "add_image(${image}): module '${module}' not found (${file})")
    endif()
    list(APPEND modules ${file})
  endforeach()

  set(out ${CMAKE_BINARY_DIR}/${image})
  set(elf ${image}-elf)
  set(bin ${out}/${image}.bin)

  add_executable(${elf} ${BOARD_SRCS} ${ARG_SOURCES} ${modules})
  set_target_properties(${elf} PROPERTIES
    OUTPUT_NAME ${image}
    SUFFIX .elf
    RUNTIME_OUTPUT_DIRECTORY ${out})

  # -I order: the board, the drivers, then the image's own folders
  board_compile(${elf})
  target_compile_options(${elf} PRIVATE ${PROJECT_COMPILE_OPTIONS})
  target_include_directories(${elf} PRIVATE ${PROJECT_COMMON} ${ARG_INCLUDES})
  board_link(${elf} ${ARG_MEMORY} ${out}/${image}.map)

  board_bin(${elf} ${bin})
  add_custom_target(${image} ALL DEPENDS ${bin})

  board_flash(${image}-flash ${bin} ${ARG_MEMORY})
  if(MEMORY_${ARG_MEMORY}_DFU)
    board_dfu(${image}-dfu ${bin} ${ARG_MEMORY})
  endif()
  board_size(${image}-size ${elf})
  board_disasm(${image}-disasm ${elf})
  board_sections(${image}-sections ${elf})
endfunction()

# An application made of several images, declared before with add_image:
# target <app> builds them all, <app>-flash flashes them in the order
# listed (the application first, then its bootloader), <app>-dfu is the DFU
# target of the image that has one
function(add_group app)
  cmake_parse_arguments(PARSE_ARGV 1 ARG "" "" "IMAGES")
  if(NOT ARG_IMAGES)
    message(FATAL_ERROR "add_group(${app}): no IMAGES")
  endif()

  add_custom_target(${app})
  add_dependencies(${app} ${ARG_IMAGES})

  # One build per image, stopping at the first failure
  set(steps "")
  foreach(image IN LISTS ARG_IMAGES)
    list(APPEND steps COMMAND ${CMAKE_COMMAND} --build ${CMAKE_BINARY_DIR} --target ${image}-flash)
  endforeach()
  add_custom_target(${app}-flash ${steps} VERBATIM)

  set(dfu "")
  foreach(image IN LISTS ARG_IMAGES)
    if(TARGET ${image}-dfu)
      list(APPEND dfu ${image}-dfu)
    endif()
  endforeach()
  if(dfu)
    add_custom_target(${app}-dfu)
    add_dependencies(${app}-dfu ${dfu})
  endif()
endfunction()
