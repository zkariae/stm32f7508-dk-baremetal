// SPDX-License-Identifier: MIT
/*!
****************************
\file       hil_bench/inc/touch_commands.h
\brief      TOUCH_ID, TOUCH_READ and TOUCH_DRAW commands of the HIL protocol firmware.

\author     Z. BEN-AKKA
\version    1.2
\date       26/11/2026

\details
  Implements protocol.md sections 6.20 to 6.22 and 6.26. The handlers have the
  CommandRun signature of commands.h and are listed in its table.
  TouchDrawPoll() is called by main.c while no byte is received.

\section touch_commands_h_version_history Version history
| Version | Date       | Author      | Description      |
|:-------:|:----------:|:------------|:-----------------|
| 1.0     | 19/11/2026 | Z. BEN-AKKA | Initial version. |
| 1.1     | 26/11/2026 | Z. BEN-AKKA | Declare TouchDrawCmd. |
| 1.2     | 26/11/2026 | Z. BEN-AKKA | TOUCH_DRAW is a mode: declare TouchDrawPoll. |
****************************
*/

#ifndef TOUCH_COMMANDS_H
#define TOUCH_COMMANDS_H

#include <stdint.h>

#include "commands.h"

/// TOUCH_ID: chip identifier of the touch controller (section 6.21).
const char *TouchIdCmd(const CommandArg *args, uint32_t count, Record *result);

/// TOUCH_READ: number of points and first point (section 6.22).
const char *TouchReadCmd(const CommandArg *args, uint32_t count, Record *result);

/// TOUCH_DRAW: start or stop the drawing mode (section 6.26).
const char *TouchDrawCmd(const CommandArg *args, uint32_t count, Record *result);

/// One step of the TOUCH_DRAW mode, called by the main loop between two requests:
/// reads the controller and draws, at most once every HIL_TOUCH_DRAW_POLL_MS;
/// does nothing while the mode is stopped (section 6.26).
void TouchDrawPoll(void);

#endif /* TOUCH_COMMANDS_H */
