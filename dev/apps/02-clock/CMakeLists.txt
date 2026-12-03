# SPDX-License-Identifier: MIT
# /*!
# ****************************
# \file       dev/apps/02-clock/CMakeLists.txt
# \brief      02-clock: the image, in internal flash, for CMake.
#
# \author     Z. BEN-AKKA
# \version    1.0
# \date       02/12/2026
#
# \section clock_cmakelists_version_history Version history
# | Version | Date       | Author      | Description      |
# |:-------:|:----------:|:------------|:-----------------|
# | 1.0     | 02/12/2026 | Z. BEN-AKKA | Initial version. |
# ****************************
# */

add_image(02-clock SOURCES main.c MODULES delay gpio led rcc)
