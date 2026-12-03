# SPDX-License-Identifier: MIT
# /*!
# ****************************
# \file       dev/apps/05-lcd-init/CMakeLists.txt
# \brief      05-lcd-init: the image, in internal flash, for CMake.
#
# \author     Z. BEN-AKKA
# \version    1.0
# \date       02/12/2026
#
# \section lcd_init_cmakelists_version_history Version history
# | Version | Date       | Author      | Description      |
# |:-------:|:----------:|:------------|:-----------------|
# | 1.0     | 02/12/2026 | Z. BEN-AKKA | Initial version. |
# ****************************
# */

add_image(05-lcd-init SOURCES main.c MODULES delay gpio ltdc rcc uart)
