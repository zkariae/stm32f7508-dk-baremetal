# SPDX-License-Identifier: MIT
# /*!
# ****************************
# \file       dev/apps/08-custombootloader/CMakeLists.txt
# \brief      08-custombootloader: the bootloader and 01-blink run from QSPI, for CMake.
#
# \author     Z. BEN-AKKA
# \version    1.0
# \date       02/12/2026
#
# \details
#   A bootloader in internal flash, and 01-blink, unchanged, relinked to run
#   from QSPI.
#
# \section custombootloader_cmakelists_version_history Version history
# | Version | Date       | Author      | Description      |
# |:-------:|:----------:|:------------|:-----------------|
# | 1.0     | 02/12/2026 | Z. BEN-AKKA | Initial version. |
# ****************************
# */

# Application first: that is the flashing order. Modules: the same as 01-blink.
add_image(08-custombootloader-app  SOURCES ../01-blink/main.c MODULES delay gpio led MEMORY qspi)
add_image(08-custombootloader-boot SOURCES main.c MODULES ${BOOT_MODULES})
add_group(08-custombootloader IMAGES 08-custombootloader-app 08-custombootloader-boot)
