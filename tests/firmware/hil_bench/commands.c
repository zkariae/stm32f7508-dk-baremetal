// SPDX-License-Identifier: MIT
/*!
****************************
\file       hil_bench/commands.c
\brief      Command table of the HIL protocol firmware: HELLO, CAPS, LED, QSPI, GPIO, LCD and touch commands.

\author     Z. BEN-AKKA
\version    1.9
\date       30/11/2026

\details
  Implements protocol.md sections 6.2 to 6.10 and 6.27; GPIO_CONFIG and the LCD
  commands (sections 6.11 to 6.19 and 6.23 to 6.25) are in lcd_commands.c, TOUCH_ID,
  TOUCH_READ and TOUCH_DRAW (sections 6.20 to 6.22 and 6.26) in touch_commands.c.
  - HELLO takes no argument and returns name, proto, fw and build, the
    values of the readiness banner.
  - CAPS returns the table names from start (default 0), as many as fit in
    one line, with next when names remain.
  - LED_SET drives LD1 on, off or to the opposite of its pin level, then
    reads the pin back; LED_GET reports that level. main.c configures the
    pin before the banner.
  - QSPI_ID, QSPI_READ, QSPI_ERASE and QSPI_WRITE check every argument
    before any flash access, so INVALID_ARGUMENT leaves the flash unchanged
    (section 7.1). Erase and write are limited to the test area; written
    bytes are not read back. main.c resets the flash before the banner.
  - QSPI_DUMP checks its arguments too, then sends DATA records of 32 bytes
    before RESULT, which carries len and the CRC-32 (section 6.27).
  A new command is added to the table only once it is specified in
  protocol.md section 6 (section 6.1).

\section commands_c_version_history Version history
| Version | Date       | Author      | Description      |
|:-------:|:----------:|:------------|:-----------------|
| 1.0     | 23/10/2026 | Z. BEN-AKKA | Initial version. |
| 1.1     | 27/10/2026 | Z. BEN-AKKA | Add LED_SET and LED_GET. |
| 1.2     | 28/10/2026 | Z. BEN-AKKA | Add QSPI_ID, QSPI_READ, QSPI_ERASE and QSPI_WRITE. |
| 1.3     | 29/10/2026 | Z. BEN-AKKA | Add the GPIO_CONFIG and LCD commands; FindArg shared as CommandFindArg. |
| 1.4     | 20/11/2026 | Z. BEN-AKKA | Add TOUCH_ID and TOUCH_READ. |
| 1.5     | 20/11/2026 | Z. BEN-AKKA | Add LCD_CIRCLE after LCD_PIXEL. |
| 1.6     | 20/11/2026 | Z. BEN-AKKA | Add LCD_LINE after LCD_CIRCLE. |
| 1.7     | 25/11/2026 | Z. BEN-AKKA | Add LCD_TEXT after LCD_LINE. |
| 1.8     | 26/11/2026 | Z. BEN-AKKA | Add TOUCH_DRAW after TOUCH_READ. |
| 1.9     | 30/11/2026 | Z. BEN-AKKA | Add QSPI_DUMP after QSPI_WRITE: DATA records and CRC-32 (protocol 2.0). |
****************************
*/

#include "commands.h"

#include <stddef.h>

#include "board.h" // BOARD_LED_LD1, GPIO_IDR
#include "defines.h"
#include "dispatch.h" // DispatchDataBegin
#include "hil_protocol.h"
#include "lcd_commands.h"
#include "qspi/qspi.h"
#include "touch_commands.h"

#define CAPS_NAMES_PREFIX_LEN 7u ///< " names=" before the names.
#define CAPS_NEXT_FIELD_MAX   9u ///< " next=255": total is 255 at most.
#define LED_READBACK_MAX      16u ///< IDR reads before LED_SET gives up: the input synchronizer lags a few cycles.

static const char *Hello(const CommandArg *args, uint32_t count, Record *result);
static const char *Caps(const CommandArg *args, uint32_t count, Record *result);
static const char *LedSet(const CommandArg *args, uint32_t count, Record *result);
static const char *LedGet(const CommandArg *args, uint32_t count, Record *result);
static const char *QspiId(const CommandArg *args, uint32_t count, Record *result);
static const char *QspiReadCmd(const CommandArg *args, uint32_t count, Record *result);
static const char *QspiEraseCmd(const CommandArg *args, uint32_t count, Record *result);
static const char *QspiWriteCmd(const CommandArg *args, uint32_t count, Record *result);
static const char *QspiDumpCmd(const CommandArg *args, uint32_t count, Record *result);

/// Fixed order: CAPS reports the names in this order.
static const Command commands[] = {
  {HIL_CMD_HELLO, Hello},
  {HIL_CMD_CAPS, Caps},
  {HIL_CMD_LED_SET, LedSet},
  {HIL_CMD_LED_GET, LedGet},
  {HIL_CMD_QSPI_ID, QspiId},
  {HIL_CMD_QSPI_READ, QspiReadCmd},
  {HIL_CMD_QSPI_ERASE, QspiEraseCmd},
  {HIL_CMD_QSPI_WRITE, QspiWriteCmd},
  {HIL_CMD_QSPI_DUMP, QspiDumpCmd}, // CAPS: 23 names, pages 8 + 7 + 8 (section 6.3)
  {HIL_CMD_GPIO_CONFIG, GpioConfigCmd},
  {HIL_CMD_LCD_INIT, LcdInitCmd},
  {HIL_CMD_LCD_CLOCK, LcdClockCmd},
  {HIL_CMD_LCD_TIMING, LcdTimingCmd},
  {HIL_CMD_LCD_LAYER, LcdLayerCmd},
  {HIL_CMD_LCD_SCAN, LcdScanCmd},
  {HIL_CMD_LCD_FILL, LcdFillCmd},
  {HIL_CMD_LCD_PIXEL, LcdPixelCmd},
  {HIL_CMD_LCD_CIRCLE, LcdCircleCmd},
  {HIL_CMD_LCD_LINE, LcdLineCmd},
  {HIL_CMD_LCD_TEXT, LcdTextCmd},
  {HIL_CMD_TOUCH_ID, TouchIdCmd},
  {HIL_CMD_TOUCH_READ, TouchReadCmd},
  {HIL_CMD_TOUCH_DRAW, TouchDrawCmd},
};

#define COMMAND_COUNT ((uint32_t)(sizeof commands / sizeof commands[0]))

/*!
\brief  HELLO: firmware identity, identical to the readiness banner.
*/
static const char *Hello(const CommandArg *args, uint32_t count, Record *result)
{
  (void)args;
  if (count != 0u) {
    return HIL_ERR_INVALID_ARGUMENT;
  }
  RecordAdd(result, HIL_KEY_NAME, HIL_FW_NAME);
  RecordAdd(result, HIL_KEY_PROTO, HIL_PROTO_VERSION_STR);
  RecordAdd(result, HIL_KEY_FW, HIL_FW_VERSION);
  RecordAdd(result, HIL_KEY_BUILD, HIL_BUILD_ID);
  return NULL;
}

/*!
\brief  CAPS: one page of command names.
*/
static const char *Caps(const CommandArg *args, uint32_t count, Record *result)
{
  uint32_t start = 0u;

  for (uint32_t i = 0u; i < count; ++i) {
    if (!RecordStrEq(args[i].key, HIL_KEY_START) || !RecordParseDec(args[i].value, COMMAND_COUNT - 1u, &start)) {
      return HIL_ERR_INVALID_ARGUMENT; // Unknown argument, or start malformed or not lower than total
    }
  }
  RecordAddDec(result, HIL_KEY_TOTAL, COMMAND_COUNT);
  RecordAddDec(result, HIL_KEY_START, start);

  uint32_t room = RecordRoom(result);
  room = (room > CAPS_NAMES_PREFIX_LEN) ? room - CAPS_NAMES_PREFIX_LEN : 0u;

  /* Add whole names while they fit, keeping room for next while names remain. */
  char names[HIL_LINE_MAX_LEN + 1u];
  uint32_t len = 0u;
  uint32_t end = start;

  while (end < COMMAND_COUNT) {
    uint32_t need = RecordStrLen(commands[end].name) + ((end > start) ? 1u : 0u);
    uint32_t reserve = (end + 1u < COMMAND_COUNT) ? CAPS_NEXT_FIELD_MAX : 0u;

    if (len + need + reserve > room) {
      break;
    }
    if (end > start) {
      names[len++] = ',';
    }
    for (const char *p = commands[end].name; *p != '\0'; ++p) {
      names[len++] = *p;
    }
    ++end;
  }
  if (end == start) {
    return HIL_ERR_INTERNAL; // Not even one name fits
  }
  names[len] = '\0';
  RecordAdd(result, HIL_KEY_NAMES, names);
  if (end < COMMAND_COUNT) {
    RecordAddDec(result, HIL_KEY_NEXT, end);
  }
  return NULL;
}

/*!
\brief  1 if LD1 is lit, from the pin level in GPIO_IDR (section 6.4).
*/
static uint32_t LedIsLit(void)
{
  uint32_t high = (GPIO_IDR(BOARD_LED_LD1.port) >> BOARD_LED_LD1.pin) & 1u;

  return (high != 0u) == (BOARD_LED_LD1.active_high != 0u);
}

/*!
\brief  LED_SET: drive LD1 and report the level read back on the pin.
*/
static const char *LedSet(const CommandArg *args, uint32_t count, Record *result)
{
  uint32_t lit;

  if (count != 1u || !RecordStrEq(args[0].key, HIL_KEY_STATE)) {
    return HIL_ERR_INVALID_ARGUMENT; // state missing, or another argument
  }
  if (RecordStrEq(args[0].value, HIL_LED_ON)) {
    lit = 1u;
  } else if (RecordStrEq(args[0].value, HIL_LED_OFF)) {
    lit = 0u;
  } else if (RecordStrEq(args[0].value, HIL_LED_TOGGLE)) {
    lit = !LedIsLit();
  } else {
    return HIL_ERR_INVALID_ARGUMENT;
  }
  if (lit) {
    LedOn(&BOARD_LED_LD1);
  } else {
    LedOff(&BOARD_LED_LD1);
  }
  for (uint32_t i = 0u; LedIsLit() != lit; ++i) {
    if (i == LED_READBACK_MAX) {
      return HIL_ERR_DEVICE_ERROR; // The pin does not follow the output
    }
  }
  RecordAdd(result, HIL_KEY_STATE, lit ? HIL_LED_ON : HIL_LED_OFF);
  return NULL;
}

/*!
\brief  LED_GET: state of LD1, unchanged.
*/
static const char *LedGet(const CommandArg *args, uint32_t count, Record *result)
{
  (void)args;
  if (count != 0u) {
    return HIL_ERR_INVALID_ARGUMENT;
  }
  RecordAdd(result, HIL_KEY_STATE, LedIsLit() ? HIL_LED_ON : HIL_LED_OFF);
  return NULL;
}

/*!
\brief  Response code of a failed qspi.c call.
\details Arguments are checked before the call, so FAILURE from the driver
         guards is a firmware fault, not a host one.
*/
static const char *QspiError(int status)
{
  return (status == TIMEOUT) ? HIL_ERR_DEVICE_TIMEOUT : HIL_ERR_INTERNAL;
}

/*!
\brief  1 if the n bytes from addr are all in the test area (section 6.6).
*/
static uint32_t InTestArea(uint32_t addr, uint32_t n)
{
  return addr >= HIL_QSPI_TEST_START && addr < HIL_QSPI_TEST_END && n <= HIL_QSPI_TEST_END - addr;
}

/*!
\brief  QSPI_ID: JEDEC identifier of the flash.
*/
static const char *QspiId(const CommandArg *args, uint32_t count, Record *result)
{
  uint32_t id;
  int status;

  (void)args;
  if (count != 0u) {
    return HIL_ERR_INVALID_ARGUMENT;
  }
  status = QspiReadJedecId(&id);
  if (status != SUCCESS) {
    return QspiError(status);
  }
  RecordAddHex32(result, HIL_KEY_JEDEC_ID, id);
  return NULL;
}

/*!
\brief  QSPI_READ: len bytes from addr, anywhere in the flash.
*/
static const char *QspiReadCmd(const CommandArg *args, uint32_t count, Record *result)
{
  const char *addr_text = CommandFindArg(args, count, HIL_KEY_ADDR);
  const char *len_text = CommandFindArg(args, count, HIL_KEY_LEN);
  uint8_t data[HIL_QSPI_DATA_MAX];
  uint32_t addr;
  uint32_t len;
  int status;

  if (count != 2u || addr_text == NULL || len_text == NULL || !RecordParseHex32(addr_text, &addr) ||
      !RecordParseDec(len_text, HIL_QSPI_DATA_MAX, &len) || len == 0u) {
    return HIL_ERR_INVALID_ARGUMENT;
  }
  if (addr >= HIL_QSPI_FLASH_SIZE || len > HIL_QSPI_FLASH_SIZE - addr) {
    return HIL_ERR_INVALID_ARGUMENT; // addr + len beyond the flash, written without overflow
  }
  status = QspiRead(addr, data, len);
  if (status != SUCCESS) {
    return QspiError(status);
  }
  RecordAddHexBytes(result, HIL_KEY_DATA, data, len);
  return NULL;
}

/*!
\brief  QSPI_ERASE: one 4 KB block of the test area.
*/
static const char *QspiEraseCmd(const CommandArg *args, uint32_t count, Record *result)
{
  const char *addr_text = CommandFindArg(args, count, HIL_KEY_ADDR);
  uint32_t addr;
  int status;

  (void)result;
  if (count != 1u || addr_text == NULL || !RecordParseHex32(addr_text, &addr) ||
      (addr % HIL_QSPI_ERASE_SIZE) != 0u || !InTestArea(addr, HIL_QSPI_ERASE_SIZE)) {
    return HIL_ERR_INVALID_ARGUMENT;
  }
  status = QspiErase4K(addr, HIL_QSPI_ERASE_TIMEOUT_MS);
  return (status == SUCCESS) ? NULL : QspiError(status);
}

/*!
\brief  QSPI_WRITE: 1 to 32 bytes of the test area, within one page.
*/
static const char *QspiWriteCmd(const CommandArg *args, uint32_t count, Record *result)
{
  const char *addr_text = CommandFindArg(args, count, HIL_KEY_ADDR);
  const char *data_text = CommandFindArg(args, count, HIL_KEY_DATA);
  uint8_t data[HIL_QSPI_DATA_MAX];
  uint32_t addr;
  uint32_t n;
  int status;

  (void)result;
  if (count != 2u || addr_text == NULL || data_text == NULL || !RecordParseHex32(addr_text, &addr)) {
    return HIL_ERR_INVALID_ARGUMENT;
  }
  n = RecordParseHexBytes(data_text, data, HIL_QSPI_DATA_MAX);
  if (n == 0u || !InTestArea(addr, n) || (addr % HIL_QSPI_PAGE_SIZE) + n > HIL_QSPI_PAGE_SIZE) {
    return HIL_ERR_INVALID_ARGUMENT; // Malformed data, outside the test area, or across a page
  }
  status = QspiProgram(addr, data, n, HIL_QSPI_PROGRAM_TIMEOUT_MS);
  return (status == SUCCESS) ? NULL : QspiError(status);
}

/*!
\brief  CRC-32 of [N9] over len bytes, continued from crc (start from HIL_CRC32_XOR).
\details Bit by bit: no table in flash, and 4096 bytes take well under 1 ms at 216 MHz.
*/
static uint32_t Crc32Update(uint32_t crc, const uint8_t *bytes, uint32_t len)
{
  for (uint32_t i = 0u; i < len; ++i) {
    crc ^= bytes[i];
    for (uint32_t bit = 0u; bit < 8u; ++bit) {
      crc = (crc >> 1) ^ (((crc & 1u) != 0u) ? HIL_CRC32_POLY : 0u);
    }
  }
  return crc;
}

/*!
\brief  QSPI_DUMP: len bytes from addr, one DATA record per 32 bytes, then len and crc32.
\details Every argument is checked before the first DATA (section 6.27).
*/
static const char *QspiDumpCmd(const CommandArg *args, uint32_t count, Record *result)
{
  const char *addr_text = CommandFindArg(args, count, HIL_KEY_ADDR);
  const char *len_text = CommandFindArg(args, count, HIL_KEY_LEN);
  uint32_t crc = HIL_CRC32_XOR;
  uint32_t addr;
  uint32_t len;
  uint32_t n;
  int status;

  if (count != 2u || addr_text == NULL || len_text == NULL || !RecordParseHex32(addr_text, &addr) ||
      !RecordParseDec(len_text, HIL_QSPI_DUMP_MAX, &len) || len == 0u) {
    return HIL_ERR_INVALID_ARGUMENT;
  }
  if (addr >= HIL_QSPI_FLASH_SIZE || len > HIL_QSPI_FLASH_SIZE - addr) {
    return HIL_ERR_INVALID_ARGUMENT; // addr + len beyond the flash, written without overflow
  }
  for (uint32_t done = 0u; done < len; done += n) {
    uint8_t data[HIL_QSPI_DUMP_LINE];
    Record line;

    n = (len - done < HIL_QSPI_DUMP_LINE) ? len - done : HIL_QSPI_DUMP_LINE;
    status = QspiRead(addr + done, data, n);
    if (status != SUCCESS) {
      return QspiError(status); // RESULT ERR after the DATA already sent (section 6.27)
    }
    DispatchDataBegin(&line);
    RecordAddHex32(&line, HIL_KEY_ADDR, addr + done);
    RecordAddHexBytes(&line, HIL_KEY_DATA, data, n);
    if (!RecordSend(&line)) {
      return HIL_ERR_INTERNAL; // 99 bytes at most: cannot happen
    }
    crc = Crc32Update(crc, data, n);
  }
  RecordAddDec(result, HIL_KEY_LEN, len);
  RecordAddHex32(result, HIL_KEY_CRC32, crc ^ HIL_CRC32_XOR);
  return NULL;
}

const Command *CommandFind(const char *name)
{
  for (uint32_t i = 0u; i < COMMAND_COUNT; ++i) {
    if (RecordStrEq(commands[i].name, name)) {
      return &commands[i];
    }
  }
  return NULL;
}

const char *CommandFindArg(const CommandArg *args, uint32_t count, const char *key)
{
  for (uint32_t i = 0u; i < count; ++i) {
    if (RecordStrEq(args[i].key, key)) {
      return args[i].value;
    }
  }
  return NULL;
}
