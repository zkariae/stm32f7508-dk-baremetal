# SPDX-License-Identifier: MIT
# /*!
# ****************************
# \file       dev/apps/11-text-console/CMakeLists.txt
# \brief      11-text-console: the text console run in place from QSPI behind the 08 bootloader, for CMake.
#
# \author     Z. BEN-AKKA
# \version    1.0
# \date       02/12/2026
#
# \section text_console_cmakelists_version_history Version history
# | Version | Date       | Author      | Description      |
# |:-------:|:----------:|:------------|:-----------------|
# | 1.0     | 02/12/2026 | Z. BEN-AKKA | Initial version. |
# ****************************
# */

# Application first: that is the flashing order
add_image(11-text-console-app  SOURCES main.c MODULES delay fb font gpio ltdc rcc terminal text uart MEMORY qspi)
add_image(11-text-console-boot SOURCES ../08-custombootloader/main.c MODULES ${BOOT_MODULES})
add_group(11-text-console IMAGES 11-text-console-app 11-text-console-boot)
