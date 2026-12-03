# SPDX-License-Identifier: MIT
# /*!
# ****************************
# \file       cmake/hil_build_id.cmake
# \brief      Write hil_build.h, the build ID of the hil-bench readiness banner.
#
# \author     Z. BEN-AKKA
# \version    1.1
# \date       03/12/2026
#
# \details
#   Script run at every build of hil-bench:
#     cmake -DREPO=<repository root> -DOUT=<hil_build.h> -P hil_build_id.cmake
#   The build ID is the abbreviated commit, with -dirty when tracked files
#   differ from it, or unknown outside a git checkout (protocol.md section
#   4.1). The header is rewritten only when its content changes: an
#   unchanged tree rebuilds nothing, a new ID rebuilds the objects that
#   include it.
#
# \section hil_build_id_cmake_version_history Version history
# | Version | Date       | Author      | Description      |
# |:-------:|:----------:|:------------|:-----------------|
# | 1.0     | 02/12/2026 | Z. BEN-AKKA | Initial version. |
# | 1.1     | 03/12/2026 | Z. BEN-AKKA | Comment without the Makefile. |
# ****************************
# */

if(NOT DEFINED REPO OR NOT DEFINED OUT)
  message(FATAL_ERROR "hil_build_id.cmake: run with -DREPO=<repository root> -DOUT=<hil_build.h>")
endif()

set(id unknown)
find_program(GIT git)
if(GIT)
  execute_process(COMMAND ${GIT} rev-parse --short=7 HEAD
    WORKING_DIRECTORY ${REPO}
    RESULT_VARIABLE failed
    OUTPUT_VARIABLE rev
    OUTPUT_STRIP_TRAILING_WHITESPACE
    ERROR_QUIET)
  if(NOT failed AND rev)
    set(id ${rev})
    # Tracked files only: an untracked file does not make the build dirty
    execute_process(COMMAND ${GIT} diff --quiet HEAD --
      WORKING_DIRECTORY ${REPO}
      RESULT_VARIABLE dirty
      OUTPUT_QUIET
      ERROR_QUIET)
    if(dirty)
      string(APPEND id -dirty)
    endif()
  endif()
endif()

set(content "#define HIL_BUILD_ID \"${id}\"\n")
if(EXISTS ${OUT})
  file(READ ${OUT} old)
endif()
if(NOT "${old}" STREQUAL "${content}")
  file(WRITE ${OUT} "${content}")
endif()
