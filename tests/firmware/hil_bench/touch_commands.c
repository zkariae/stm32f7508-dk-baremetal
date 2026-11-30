// SPDX-License-Identifier: MIT
/*!
****************************
\file       hil_bench/touch_commands.c
\brief      TOUCH_ID, TOUCH_READ and TOUCH_DRAW commands of the HIL protocol firmware.

\author     Z. BEN-AKKA
\version    1.3
\date       26/11/2026

\details
  Implements protocol.md sections 6.20 to 6.22 and 6.26.
  - The FT5336 reset is NRST: no access before HIL_TOUCH_START_MS after the
    start, so a command received earlier waits until then (section 6.20).
  - The first touch command of the session that reaches the controller
    configures I2C3. TOUCH_ID and TOUCH_READ do not depend on LCD_INIT;
    TOUCH_DRAW is also an LCD command and returns BUSY before it.
  - TOUCH_DRAW checks BUSY, then every argument, before any wait or bus
    access. state=on configures I2C3, then starts the mode (stored point
    cleared, counters at 0) or, if it runs, only changes its radius and
    colour. state=off reports the counters, then stops the mode.
  - TouchDrawPoll(), called by main.c between two requests, reads the first
    point as TOUCH_READ does, at most once every HIL_TOUCH_DRAW_POLL_MS, and
    draws it with the stroke functions of lcd_commands.c: a disc, or a
    stroke from the stored point. points=0 and a touch error end the stroke;
    an error is counted and the mode goes on.
  - Driver results map to the protocol codes: TIMEOUT (no acknowledge, or a
    wait past its limit) gives DEVICE_TIMEOUT; FAILURE (bus error, lost
    arbitration) gives DEVICE_ERROR. A count above 5 points is no touch
    and gives points=0 (section 6.20).

\section touch_commands_c_version_history Version history
| Version | Date       | Author      | Description      |
|:-------:|:----------:|:------------|:-----------------|
| 1.0     | 19/11/2026 | Z. BEN-AKKA | Initial version. |
| 1.1     | 20/11/2026 | Z. BEN-AKKA | Drop the touch count from the DEVICE_ERROR causes. |
| 1.2     | 26/11/2026 | Z. BEN-AKKA | Add TOUCH_DRAW. |
| 1.3     | 26/11/2026 | Z. BEN-AKKA | TOUCH_DRAW is a drawing mode: on and off, TouchDrawPoll. |
****************************
*/

#include "touch_commands.h"

#include <stddef.h>

#include "board.h" // BOARD_I2C_TOUCH, FT5336_ADDR
#include "defines.h"
#include "delay/delay.h"
#include "hil_protocol.h"
#include "lcd_commands.h" // LcdIsReady, LcdStrokeTo, LcdStrokeEnd, LcdStrokeStored
#include "touch/touch.h"

#define CHIP_ID_TEXT_LEN 4u ///< "0x" and two digits (section 6.21).
#define COLOR_TEXT_MAX   6u ///< "0x" and at most 4 digits (section 6.12).

static uint8_t touch_ready; ///< I2C3 configured in this session.

static uint8_t draw_on;       ///< The TOUCH_DRAW mode runs (section 6.26).
static uint32_t draw_radius;  ///< Radius and colour of the mode.
static uint16_t draw_color;
static uint32_t draw_last_ms; ///< SysTickMs() of the last controller read of the mode.
static uint32_t draw_points;  ///< Counters of the off result, since the on that started the mode.
static uint32_t draw_strokes;
static uint32_t draw_errors;

/*!
\brief  Protocol code of a failed touch driver call (section 6.20).
*/
static const char *TouchError(int rc)
{
  return (rc == TIMEOUT) ? HIL_ERR_DEVICE_TIMEOUT : HIL_ERR_DEVICE_ERROR;
}

/*!
\brief  Wait for the controller start time, then configure I2C3 once.
\details The wait ends HIL_TOUCH_START_MS after the start at the latest, well
         within the 2 s response timeout (section 6.20).
\return NULL, or DEVICE_TIMEOUT if the I2C3 kernel clock does not start.
*/
static const char *TouchStart(void)
{
  while (SysTickMs() < HIL_TOUCH_START_MS) {
  }
  if (!touch_ready) {
    if (TouchInit(&BOARD_I2C_TOUCH) != SUCCESS) {
      return HIL_ERR_DEVICE_TIMEOUT; // HSI did not become ready
    }
    touch_ready = 1u;
  }
  return NULL;
}

/*!
\brief  Append the chip_id field: 0x and two uppercase hexadecimal digits (section 6.21).
*/
static void AddChipId(Record *result, uint8_t id)
{
  static const char digits[] = "0123456789ABCDEF";
  char text[CHIP_ID_TEXT_LEN + 1u] = {'0', 'x', digits[id >> 4], digits[id & 0xFu], '\0'};

  RecordAdd(result, HIL_KEY_CHIP_ID, text);
}

const char *TouchIdCmd(const CommandArg *args, uint32_t count, Record *result)
{
  const char *code;
  uint8_t id;
  int rc;

  (void)args;
  if (count != 0u) {
    return HIL_ERR_INVALID_ARGUMENT; // Before any wait or bus access
  }
  code = TouchStart();
  if (code != NULL) {
    return code;
  }
  rc = TouchReadId(&BOARD_I2C_TOUCH, FT5336_ADDR, &id);
  if (rc != SUCCESS) {
    return TouchError(rc);
  }
  AddChipId(result, id);
  return NULL;
}

const char *TouchReadCmd(const CommandArg *args, uint32_t count, Record *result)
{
  const char *code;
  uint32_t points;
  TouchPoint p1;
  int rc;

  (void)args;
  if (count != 0u) {
    return HIL_ERR_INVALID_ARGUMENT; // Before any wait or bus access
  }
  code = TouchStart();
  if (code != NULL) {
    return code;
  }
  rc = TouchRead(&BOARD_I2C_TOUCH, FT5336_ADDR, &points, &p1);
  if (rc != SUCCESS) {
    return TouchError(rc);
  }
  RecordAddDec(result, HIL_KEY_POINTS, points);
  if (points >= 1u) {
    RecordAddDec(result, HIL_KEY_X, p1.x);
    RecordAddDec(result, HIL_KEY_Y, p1.y);
  }
  return NULL;
}

/*!
\brief  TOUCH_DRAW state=on: check radius and color, configure I2C3, start or update the mode.
*/
static const char *DrawOn(const CommandArg *args, uint32_t count)
{
  const char *radius_text = CommandFindArg(args, count, HIL_KEY_RADIUS);
  const char *color_text = CommandFindArg(args, count, HIL_KEY_COLOR);
  uint32_t radius;
  uint32_t color;
  const char *code;

  if (count != 3u || radius_text == NULL || color_text == NULL ||
      !RecordParseDec(radius_text, HIL_LCD_LINE_RADIUS_MAX, &radius) || radius < HIL_LCD_RADIUS_MIN ||
      RecordStrLen(color_text) > COLOR_TEXT_MAX || !RecordParseHex32(color_text, &color)) {
    return HIL_ERR_INVALID_ARGUMENT; // Mode, stored point and framebuffer unchanged
  }
  code = TouchStart();
  if (code != NULL) {
    return code; // The mode stays as it was: stopped, since I2C3 is configured once it runs
  }
  if (!draw_on) {
    LcdStrokeEnd();
    draw_points = 0u;
    draw_strokes = 0u;
    draw_errors = 0u;
    draw_last_ms = SysTickMs();
    draw_on = 1u;
  }
  draw_radius = radius; // A running mode only changes its radius and colour
  draw_color = (uint16_t)color;
  return NULL;
}

/*!
\brief  TOUCH_DRAW state=off: the counters, then stop; zeros if the mode was stopped.
*/
static void DrawOff(Record *result)
{
  RecordAddDec(result, HIL_KEY_POINTS, draw_points);
  RecordAddDec(result, HIL_KEY_STROKES, draw_strokes);
  RecordAddDec(result, HIL_KEY_ERRORS, draw_errors);
  draw_on = 0u;
  draw_points = 0u;
  draw_strokes = 0u;
  draw_errors = 0u;
  LcdStrokeEnd();
}

const char *TouchDrawCmd(const CommandArg *args, uint32_t count, Record *result)
{
  const char *state = CommandFindArg(args, count, HIL_KEY_STATE);

  if (!LcdIsReady()) {
    return HIL_ERR_BUSY; // Before any wait or bus access (section 6.26)
  }
  if (state != NULL && RecordStrEq(state, HIL_TOUCH_DRAW_ON)) {
    return DrawOn(args, count);
  }
  if (state != NULL && RecordStrEq(state, HIL_TOUCH_DRAW_OFF) && count == 1u) {
    DrawOff(result);
    return NULL;
  }
  return HIL_ERR_INVALID_ARGUMENT;
}

void TouchDrawPoll(void)
{
  uint32_t points;
  TouchPoint p1;
  uint32_t now;

  if (!draw_on) {
    return;
  }
  now = SysTickMs();
  if (now - draw_last_ms < HIL_TOUCH_DRAW_POLL_MS) {
    return; // Unsigned difference: right across the wrap of the tick
  }
  draw_last_ms = now;
  if (TouchRead(&BOARD_I2C_TOUCH, FT5336_ADDR, &points, &p1) != SUCCESS) {
    LcdStrokeEnd();
    ++draw_errors;
    return;
  }
  if (points == 0u) {
    LcdStrokeEnd();
    return;
  }
  ++draw_points;
  if (!LcdStrokeStored()) {
    ++draw_strokes; // This read starts a stroke: a disc
  }
  LcdStrokeTo(p1.x, p1.y, draw_radius, draw_color);
}
