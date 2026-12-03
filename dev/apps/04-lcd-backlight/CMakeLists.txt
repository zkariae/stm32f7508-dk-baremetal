# SPDX-License-Identifier: MIT
# /*!
# ****************************
# \file       dev/apps/04-lcd-backlight/CMakeLists.txt
# \brief      04-lcd-backlight: the image, in internal flash, for CMake.
#
# \author     Z. BEN-AKKA
# \version    1.0
# \date       02/12/2026
#
# \section lcd_backlight_cmakelists_version_history Version history
# | Version | Date       | Author      | Description      |
# |:-------:|:----------:|:------------|:-----------------|
# | 1.0     | 02/12/2026 | Z. BEN-AKKA | Initial version. |
# ****************************
# */

add_image(04-lcd-backlight SOURCES main.c MODULES delay gpio led rcc uart)
