# SPDX-License-Identifier: MIT
# /*!
# ****************************
# \file       dev/apps/09-securebootloader/CMakeLists.txt
# \brief      09-securebootloader: the bootloader that pins the hash of 01-blink run from QSPI, for CMake.
#
# \author     Z. BEN-AKKA
# \version    1.0
# \date       02/12/2026
#
# \details
#   The same pair as 08, but the bootloader compiles in the SHA-256 of the
#   application (app_hash.h, written by fwhash.py) and refuses anything
#   else. Change the application, and the header, then the bootloader, are
#   rebuilt. 09-securebootloader-tamper flashes a modified application the
#   bootloader must refuse.
#
# \section securebootloader_cmakelists_version_history Version history
# | Version | Date       | Author      | Description      |
# |:-------:|:----------:|:------------|:-----------------|
# | 1.0     | 02/12/2026 | Z. BEN-AKKA | Initial version. |
# ****************************
# */

# Application first: that is the flashing order. Modules: the same as 01-blink.
add_image(09-securebootloader-app SOURCES ../01-blink/main.c MODULES delay gpio led MEMORY qspi)

set(app_bin  ${CMAKE_BINARY_DIR}/09-securebootloader-app/09-securebootloader-app.bin)
set(boot_out ${CMAKE_BINARY_DIR}/09-securebootloader-boot)
set(app_hash ${boot_out}/app_hash.h)

add_custom_command(OUTPUT ${app_hash}
  COMMAND ${CMAKE_COMMAND} -E make_directory ${boot_out}
  COMMAND python3 ${BOARD_TOOLS}/fwhash.py ${app_bin} > ${app_hash}.tmp
  COMMAND ${CMAKE_COMMAND} -E rename ${app_hash}.tmp ${app_hash}
  DEPENDS ${app_bin} ${BOARD_TOOLS}/fwhash.py
  VERBATIM)

add_image(09-securebootloader-boot SOURCES main.c sha256.c MODULES ${BOOT_MODULES} INCLUDES ${boot_out})
# Generated before main.c is compiled; main.c is rebuilt when it changes
target_sources(09-securebootloader-boot-elf PRIVATE ${app_hash})

add_group(09-securebootloader IMAGES 09-securebootloader-app 09-securebootloader-boot)

# 01-blink's DelayCycles(1000000) puts 1000000 in a literal pool. A quarter
# of it is a working blink, four times faster, that nobody signed off.
set(tampered ${CMAKE_BINARY_DIR}/09-securebootloader-app/tampered.bin)

add_custom_command(OUTPUT ${tampered}
  COMMAND python3 ${BOARD_TOOLS}/tamper.py ${app_bin} ${tampered} 0x000f4240 0x0003d090
  DEPENDS ${app_bin} ${BOARD_TOOLS}/tamper.py
  VERBATIM)

board_flash(09-securebootloader-tamper ${tampered} qspi)
add_dependencies(09-securebootloader-tamper 09-securebootloader)
