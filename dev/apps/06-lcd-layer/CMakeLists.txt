# SPDX-License-Identifier: MIT
# /*!
# ****************************
# \file       dev/apps/06-lcd-layer/CMakeLists.txt
# \brief      06-lcd-layer: the image, in internal flash, for CMake.
#
# \author     Z. BEN-AKKA
# \version    1.0
# \date       02/12/2026
#
# \section lcd_layer_cmakelists_version_history Version history
# | Version | Date       | Author      | Description      |
# |:-------:|:----------:|:------------|:-----------------|
# | 1.0     | 02/12/2026 | Z. BEN-AKKA | Initial version. |
# ****************************
# */

add_image(06-lcd-layer SOURCES main.c MODULES delay fb gpio ltdc rcc uart)
