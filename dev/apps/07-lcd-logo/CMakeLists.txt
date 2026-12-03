# SPDX-License-Identifier: MIT
# /*!
# ****************************
# \file       dev/apps/07-lcd-logo/CMakeLists.txt
# \brief      07-lcd-logo in internal flash, and 07-lcd-logo-xip run in place from QSPI, for CMake.
#
# \author     Z. BEN-AKKA
# \version    1.0
# \date       02/12/2026
#
# \details
#   07-lcd-logo-xip pairs the 08 bootloader with 07-lcd-logo, unchanged,
#   relinked to run from QSPI. The bootloader runs the QUADSPI at HCLK / 2,
#   so the logo application may switch to 216 MHz.
#
# \section lcd_logo_cmakelists_version_history Version history
# | Version | Date       | Author      | Description      |
# |:-------:|:----------:|:------------|:-----------------|
# | 1.0     | 02/12/2026 | Z. BEN-AKKA | Initial version. |
# ****************************
# */

set(logo_modules delay fb gpio ltdc rcc uart)

add_image(07-lcd-logo SOURCES main.c MODULES ${logo_modules})

# Application first: that is the flashing order
add_image(07-lcd-logo-xip-app  SOURCES main.c MODULES ${logo_modules} MEMORY qspi)
add_image(07-lcd-logo-xip-boot SOURCES ../08-custombootloader/main.c MODULES ${BOOT_MODULES})
add_group(07-lcd-logo-xip IMAGES 07-lcd-logo-xip-app 07-lcd-logo-xip-boot)
