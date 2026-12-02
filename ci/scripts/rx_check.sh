#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# /*!
# ****************************
# \file       rx_check.sh
# \brief      Run the UART T1-T8 checks on the board.
#
# \author     Z. BEN-AKKA
# \version    1.1
# \date       02/12/2026
#
# \details
#   UART T1-T8 stage of the Jenkins pipeline (ci/README.md section 4), also
#   run by hand with the board connected. Flashes the uart-diag image, resets
#   the board, then runs tests/host/rx_check/uart_rx_check.py. Returns its
#   exit code: 0 all passed, 1 a test failed, 2 configuration or serial error.
#
#     ci/scripts/rx_check.sh                   T1-T8, port from bench.yaml (Jenkins)
#     ci/scripts/rx_check.sh --only T1 T3      arguments go to uart_rx_check.py
#
#   Can be run from any folder: it moves to the repository root.
#
# \section rx_check_sh_version_history Version history
# | Version | Date       | Author      | Description      |
# |:-------:|:----------:|:------------|:-----------------|
# | 1.0     | 03/11/2026 | Z. BEN-AKKA | Initial version. |
# | 1.1     | 02/12/2026 | Z. BEN-AKKA | Flash and reset through the CMake preset. |
# ****************************
# */

set -euo pipefail

# CMake preset of the board (CMakePresets.json); its build folder is work/build/<preset>
PRESET=stm32f7508-dk

cd "$(git rev-parse --show-toplevel)"

# Quick when the build folder is already configured, needed on a fresh checkout
echo "rx_check.sh: cmake --preset $PRESET"
cmake --preset "$PRESET"

# uart_rx_check.py does not flash: the board may still run hil-bench
echo "rx_check.sh: cmake uart-diag-flash"
cmake --build --preset "$PRESET" --target uart-diag-flash

echo "rx_check.sh: cmake reset"
cmake --build --preset "$PRESET" --target reset

echo "rx_check.sh: T1-T8"
python3 tests/host/rx_check/uart_rx_check.py "$@"

echo "rx_check.sh: all checks passed"
