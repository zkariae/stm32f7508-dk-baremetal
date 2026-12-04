#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# /*!
# ****************************
# \file       build.sh
# \brief      Run the CI checks that need no board.
#
# \author     Z. BEN-AKKA
# \version    1.4
# \date       04/12/2026
#
# \details
#   Build stage of the Jenkins pipeline (ci/README.md section 4), also run by
#   hand before pushing a branch. Builds every image, checks the C format,
#   runs the host unit tests against the fake firmware, runs the TUI tests
#   and collects the HIL tests without running them. Stops at the first
#   failing check with a non-zero exit code.
#
#     ci/scripts/build.sh           keep work/build/ from previous builds
#     ci/scripts/build.sh --clean   remove work/build/<board> first (Jenkins)
#
#   Can be run from any folder: it moves to the repository root.
#
# \section build_sh_version_history Version history
# | Version | Date       | Author      | Description      |
# |:-------:|:----------:|:------------|:-----------------|
# | 1.0     | 03/11/2026 | Z. BEN-AKKA | Initial version. |
# | 1.1     | 09/11/2026 | Z. BEN-AKKA | Run the TUI tests (catalogue against hil_protocol.h). |
# | 1.2     | 02/12/2026 | Z. BEN-AKKA | Format check with the script of the board submodule. |
# | 1.3     | 02/12/2026 | Z. BEN-AKKA | Build every image with the CMake preset. |
# | 1.4     | 04/12/2026 | Z. BEN-AKKA | The TUI tests are in tests/tui. |
# ****************************
# */

set -euo pipefail

# CMake preset of the board (CMakePresets.json); its build folder is work/build/<preset>
PRESET=stm32f7508-dk

cd "$(git rev-parse --show-toplevel)"

if [[ "${1:-}" == "--clean" ]]; then
  echo "build.sh: remove work/build/$PRESET"
  rm -rf "work/build/$PRESET"
fi

echo "build.sh: cmake --preset $PRESET"
cmake --preset "$PRESET"

echo "build.sh: cmake --build --preset $PRESET"
cmake --build --preset "$PRESET"

echo "build.sh: format check"
stm32f7508-dk/board/scripts/format_cxx.sh --check

# Adapters against the fake firmware (tests/host/hil/unit), no board
echo "build.sh: unit tests"
python3 -m pytest tests/host/hil -m unit -q

# TUI catalogue against hil_protocol.h and form checks, no board (tests/tui)
echo "build.sh: TUI tests"
python3 -m pytest tests/tui -q

# Imports every test file and expands the parametrize lists, runs nothing
echo "build.sh: test collection"
python3 -m pytest tests/host/hil --collect-only -q

echo "build.sh: all checks passed"
