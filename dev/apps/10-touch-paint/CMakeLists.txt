# SPDX-License-Identifier: MIT
# /*!
# ****************************
# \file       dev/apps/10-touch-paint/CMakeLists.txt
# \brief      10-touch-paint: the paint application run in place from QSPI behind the 08 bootloader, for CMake.
#
# \author     Z. BEN-AKKA
# \version    1.0
# \date       02/12/2026
#
# \section touch_paint_cmakelists_version_history Version history
# | Version | Date       | Author      | Description      |
# |:-------:|:----------:|:------------|:-----------------|
# | 1.0     | 02/12/2026 | Z. BEN-AKKA | Initial version. |
# ****************************
# */

# Application first: that is the flashing order
add_image(10-touch-paint-app  SOURCES main.c MODULES delay fb gpio i2c ltdc rcc touch uart MEMORY qspi)
add_image(10-touch-paint-boot SOURCES ../08-custombootloader/main.c MODULES ${BOOT_MODULES})
add_group(10-touch-paint IMAGES 10-touch-paint-app 10-touch-paint-boot)
