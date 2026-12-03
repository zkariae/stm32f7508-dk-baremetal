# SPDX-License-Identifier: MIT
# /*!
# ****************************
# \file       dev/apps/01-blink/CMakeLists.txt
# \brief      01-blink: the image, in internal flash, for CMake.
#
# \author     Z. BEN-AKKA
# \version    1.0
# \date       02/12/2026
#
# \section blink_cmakelists_version_history Version history
# | Version | Date       | Author      | Description      |
# |:-------:|:----------:|:------------|:-----------------|
# | 1.0     | 02/12/2026 | Z. BEN-AKKA | Initial version. |
# ****************************
# */

add_image(01-blink SOURCES main.c MODULES delay gpio led)
