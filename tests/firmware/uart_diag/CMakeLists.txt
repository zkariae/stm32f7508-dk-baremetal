# SPDX-License-Identifier: MIT
# /*!
# ****************************
# \file       tests/firmware/uart_diag/CMakeLists.txt
# \brief      uart-diag: the UART driver diagnostic of uart_rx_check.py T1-T8, for CMake.
#
# \author     Z. BEN-AKKA
# \version    1.0
# \date       02/12/2026
#
# \section uart_diag_cmakelists_version_history Version history
# | Version | Date       | Author      | Description      |
# |:-------:|:----------:|:------------|:-----------------|
# | 1.0     | 02/12/2026 | Z. BEN-AKKA | Initial version. |
# ****************************
# */

# Raw echo and RX error markers, in internal flash
add_image(uart-diag SOURCES main.c MODULES gpio uart led)
