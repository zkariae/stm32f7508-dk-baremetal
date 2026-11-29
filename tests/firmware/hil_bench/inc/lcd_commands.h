// SPDX-License-Identifier: MIT
/*!
****************************
\file       hil_bench/inc/lcd_commands.h
\brief      GPIO_CONFIG and LCD commands of the HIL protocol firmware.

\author     Z. BEN-AKKA
\version    1.5
\date       26/11/2026

\details
  Implements protocol.md sections 6.11 to 6.19 and 6.23 to 6.26. The handlers have
  the CommandRun signature of commands.h and are listed in its table. The stroke
  functions serve TOUCH_DRAW, whose handler is in touch_commands.c: the stored
  point stays next to the framebuffer, so LCD_INIT clears it.

\section lcd_commands_h_version_history Version history
| Version | Date       | Author      | Description      |
|:-------:|:----------:|:------------|:-----------------|
| 1.0     | 29/10/2026 | Z. BEN-AKKA | Initial version. |
| 1.1     | 20/11/2026 | Z. BEN-AKKA | Declare LcdCircleCmd. |
| 1.2     | 20/11/2026 | Z. BEN-AKKA | Declare LcdLineCmd. |
| 1.3     | 25/11/2026 | Z. BEN-AKKA | Declare LcdTextCmd. |
| 1.4     | 26/11/2026 | Z. BEN-AKKA | Declare the stroke functions of TOUCH_DRAW. |
| 1.5     | 26/11/2026 | Z. BEN-AKKA | Declare LcdStrokeStored for the TOUCH_DRAW counters. |
****************************
*/

#ifndef LCD_COMMANDS_H
#define LCD_COMMANDS_H

#include <stdint.h>

#include "commands.h"

/// GPIO_CONFIG: mode, alternate function and level of one pin (section 6.11).
const char *GpioConfigCmd(const CommandArg *args, uint32_t count, Record *result);

/// LCD_INIT: bring up the panel with a black frame (section 6.13).
const char *LcdInitCmd(const CommandArg *args, uint32_t count, Record *result);

/// LCD_CLOCK: PLLSAI state and pixel clock (section 6.14).
const char *LcdClockCmd(const CommandArg *args, uint32_t count, Record *result);

/// LCD_TIMING: panel timings decoded from the LTDC (section 6.15).
const char *LcdTimingCmd(const CommandArg *args, uint32_t count, Record *result);

/// LCD_LAYER: configuration of LTDC layer 1 (section 6.16).
const char *LcdLayerCmd(const CommandArg *args, uint32_t count, Record *result);

/// LCD_SCAN: frames scanned and FIFO underrun during a window (section 6.17).
const char *LcdScanCmd(const CommandArg *args, uint32_t count, Record *result);

/// LCD_FILL: set every framebuffer pixel to one colour (section 6.18).
const char *LcdFillCmd(const CommandArg *args, uint32_t count, Record *result);

/// LCD_PIXEL: read one framebuffer pixel (section 6.19).
const char *LcdPixelCmd(const CommandArg *args, uint32_t count, Record *result);

/// LCD_CIRCLE: fill a disc of the framebuffer with one colour (section 6.23).
const char *LcdCircleCmd(const CommandArg *args, uint32_t count, Record *result);

/// LCD_LINE: draw a stroke of discs between two points (section 6.24).
const char *LcdLineCmd(const CommandArg *args, uint32_t count, Record *result);

/// LCD_TEXT: draw characters side by side on one line (section 6.25).
const char *LcdTextCmd(const CommandArg *args, uint32_t count, Record *result);

/// 1 once LCD_INIT has succeeded in this session (section 6.12).
int LcdIsReady(void);

/// TOUCH_DRAW at (x, y): the disc of section 6.23 if no point is stored, else the
/// stroke of section 6.24 from the stored point; (x, y) is then stored (section 6.26).
void LcdStrokeTo(uint32_t x, uint32_t y, uint32_t radius, uint16_t color);

/// TOUCH_DRAW without a point, or a touch error: clear the stored point (section 6.26).
void LcdStrokeEnd(void);

/// 1 if TOUCH_DRAW has a stored point: the next LcdStrokeTo draws a stroke, not a disc (section 6.26).
int LcdStrokeStored(void);

#endif /* LCD_COMMANDS_H */
