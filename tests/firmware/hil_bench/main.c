// SPDX-License-Identifier: MIT
/*!
****************************
\file       hil_bench/main.c
\brief      Entry point of the HIL protocol firmware.

\author     Z. BEN-AKKA
\version    1.5
\date       26/11/2026

\details
  Firmware of the hil-bench image, which implements tests/protocol.md.
  At boot it saves the reset cause first (section 4.2), runs the core at
  216 MHz from the HSE, or stays on HSI if the HSE does not start (section
  6.12), starts USART1 at 115200 baud, turns LD1 off (section 6.4), starts
  the 1 ms SysTick, resets the QSPI flash, clocked at HCLK / 2, and sends one
  READY banner (section 4.1). Bytes received
  before the end of the banner are discarded. The main loop then reads the
  UART receive events, assembles lines (line.c) and answers each request
  (dispatch.c). While no byte is received, the main loop runs one step of
  the TOUCH_DRAW mode (touch_commands.c, section 6.26), at most once every
  10 ms. Only protocol records are sent on the link (section 2.3).
  UART driver diagnostics live in the separate uart-diag image
  (tests/firmware/uart_diag/).

\section hil_bench_main_c_version_history Version history
| Version | Date       | Author      | Description                                  |
|:-------:|:----------:|:------------|:---------------------------------------------|
| 1.0     | 22/10/2026 | Z. BEN-AKKA | Initial version: silent protocol entry point. |
| 1.1     | 23/10/2026 | Z. BEN-AKKA | Send the READY banner and serve protocol requests. |
| 1.2     | 27/10/2026 | Z. BEN-AKKA | Turn LD1 off before the readiness banner. |
| 1.3     | 28/10/2026 | Z. BEN-AKKA | Start SysTick and reset the QSPI flash before the banner. |
| 1.4     | 29/10/2026 | Z. BEN-AKKA | Run the core at 216 MHz from the HSE before the banner. |
| 1.5     | 26/11/2026 | Z. BEN-AKKA | Run the TOUCH_DRAW mode while no byte is received. |
****************************
*/

#include "board.h"
#include "delay/delay.h"
#include "dispatch.h"
#include "hil_protocol.h"
#include "line.h"
#include "protocol.h"
#include "qspi/qspi.h"
#include "rcc/rcc.h"
#include "reset_cause.h"
#include "touch_commands.h" // TouchDrawPoll

static LineAssembler line; ///< Zero-initialized: no line in progress.

/*!
\brief  Send the readiness banner (protocol.md section 4.1).
*/
static void SendBanner(void)
{
  Record banner;

  RecordBegin(&banner, HIL_REC_READY);
  RecordAdd(&banner, HIL_KEY_NAME, HIL_FW_NAME);
  RecordAdd(&banner, HIL_KEY_FW, HIL_FW_VERSION);
  RecordAdd(&banner, HIL_KEY_PROTO, HIL_PROTO_VERSION_STR);
  RecordAdd(&banner, HIL_KEY_BUILD, HIL_BUILD_ID);
  RecordAdd(&banner, HIL_KEY_RESET, ResetCauseToken());
  RecordAddHex32(&banner, HIL_KEY_RESET_FLAGS, ResetCauseFlags());
  RecordSend(&banner);
}

int main(void)
{
  ResetCauseCapture(); // Before anything else (section 4.2)

  uint32_t core_hz = SYSCLK_HZ;
  uint32_t uart_hz = APB2_HZ;
  if (RccInit216MHz(HSE_HZ) != SUCCESS) {
    RCC_CFGR = 0u; // Back on HSI with /1 prescalers: LCD_INIT reports DEVICE_ERROR (section 6.12)
    core_hz = HSI_HZ;
    uart_hz = HSI_HZ;
  }

  UartInit(&BOARD_UART_VCP, uart_hz, HIL_UART_BAUDRATE);
  UartRxStart(&BOARD_UART_VCP);

  LedInit(&BOARD_LED_LD1); // Port clock and PI1 output: LED_SET and LED_GET use them
  LedOff(&BOARD_LED_LD1);  // LD1 off after any reset, before the banner (section 6.4)

  SysTickInit(core_hz); // 1 ms tick: QSPI_ERASE and QSPI_WRITE bound their waits with it

  BoardQspiPinsInit();
  QspiInit(N25Q128A_SIZE_LOG2, 1u); // HCLK / 2: 108 MHz, the flash maximum, or 8 MHz on HSI
  (void)QspiSoftwareReset();        // The flash is not reset with the MCU; a failure shows on QSPI_ID

  SendBanner();
  UartFlush(&BOARD_UART_VCP);
  UartRxFlush(&BOARD_UART_VCP); // Drop the bytes received before the end of the banner

  for (;;) {
    UartRxEvent event;

    if (!UartRxGet(&BOARD_UART_VCP, &event)) {
      TouchDrawPoll(); // Returns at once while the mode is stopped (section 6.26)
      continue;
    }
    switch (LinePush(&line, event)) {
    case LINE_READY:
      DispatchLine(line.text);
      break;
    case LINE_TOO_LONG:
      DispatchFrameError(HIL_FRAME_LINE_TOO_LONG);
      break;
    case LINE_BAD_FRAME:
      DispatchFrameError(HIL_FRAME_BAD_FRAME);
      break;
    case LINE_NONE:
      break;
    }
  }
}
