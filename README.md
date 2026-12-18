# Bare-Metal STM32F7508-DK: Register-Level Drivers with Hardware-in-the-Loop Testing

[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE) ![MCU: STM32F750 Cortex-M7](https://img.shields.io/badge/MCU-STM32F750%20Cortex--M7-informational) ![C: bare-metal](https://img.shields.io/badge/C-bare--metal-orange) ![HIL: tested on board](https://img.shields.io/badge/HIL-tested%20on%20board-success)

## Abstract

Bare-metal C firmware for the STMicroelectronics STM32F7508-DK board (STM32F750N8, Cortex-M7), written at register level: no HAL and no CMSIS. The register definitions come from the reference manual RM0385 (`mcu.h`). The repository contains the drivers, eleven demonstration applications and a Hardware-in-the-Loop (HIL) bench that tests the drivers on the real board.

The bench firmware `hil-bench` speaks a line-based text protocol over the ST-LINK virtual COM port (UART, 115200 8N1). A pytest suite, a UART RX check and a terminal UI drive it from the host, and a Jenkins pipeline runs the tests on the board for each pull request.

![HIL loop animation: pytest sends CMD over the UART, the firmware drives LD1, answers RESULT then END, and the test passes](docs/images/hil_loop.gif)

The host sends `CMD id=<n> command=<NAME> k=v…`. The firmware answers `RESULT id=<n> status=OK|ERR …`, then `END id=<n>`. The normative specification is [tests/protocol.md](tests/protocol.md) (protocol 2.0, RFC 2119 keywords).

## Key features

- **Register-level drivers**: boot, delay, fb, font, gpio, i2c, led, ltdc, qspi, rcc, terminal, text, touch and uart. The hardware is a parameter (descriptors in `board.h`).
- **HIL bench**: `hil-bench` fw 2.0.0 with 23 commands (LED, QSPI, GPIO, LCD, touch, text and a QSPI dump).
- **Host tests**: 384 pytest tests collected (markers `smoke`, `protocol`, `led`, `qspi`, `lcd`, `touch`, `unit`); `unit` runs without the board on a fake firmware.
- **UART RX driver checks** T1–T8.
- **Textual TUI** to send commands, browse and run tests, watch the UART monitor and export reports.
- **Execute in place (XIP)** from the QSPI flash at `0x90000000`, behind a custom or a secure bootloader (SHA-256 check in constant time).
- **CI**: Jenkins builds every image and runs UART T1–T8 and the HIL tests on the board (required check `continuous-integration/jenkins/pr-merge`).
- **Doxygen** documentation through the `documentation` target.

## Project architecture

![Architecture of the project](docs/images/architecture.svg)

| Path | Content |
|:--|:--|
| `CMakeLists.txt`, `CMakePresets.json`, `cmake/` | Build system |
| `stm32f7508-dk/` | Board submodule: registers, startup, linker scripts, drivers, host tools ([README](stm32f7508-dk/README.md)) |
| `dev/apps/` | Demonstration applications |
| `tests/firmware/` | `hil_bench` and `uart_diag` firmware |
| `tests/host/` | pytest HIL suite, `rx_check`, shared configuration |
| `tests/tui/` | Terminal UI of the bench |
| `tests/protocol.md` | HIL protocol specification |
| `ci/` | Jenkins pipeline ([README](ci/README.md)) |
| `docs/` | Images and demonstration GIFs |

Applications in `dev/apps/`:

| App | Description |
|:--|:--|
| `01-blink` | Blink LD1 (busy-wait) |
| `02-clock` | 216 MHz clock, 1 Hz SysTick heartbeat |
| `03-uart` | Print the clock configuration over USART1 (ST-LINK VCP) |
| `04-lcd-backlight` | Power the panel, cycle the backlight |
| `05-lcd-init` | LTDC drives the panel with a solid colour |
| `06-lcd-layer` | RGB565 framebuffer through LTDC layer 1, test pattern and bouncing square |
| `07-lcd-logo` | Palette-indexed logo over a gradient splash (also `07-lcd-logo-xip`, from QSPI) |
| `08-custombootloader` | Maps the QSPI, checks and starts the app in place |
| `09-securebootloader` | Starts only the app it was built for; has a `-tamper` target |
| `10-touch-paint` | Paint with a finger, FT5336 on I2C3, XIP ([README](dev/apps/10-touch-paint/README.md)) |
| `11-text-console` | UART text shown on the LCD, 60×17 terminal, XIP ([README](dev/apps/11-text-console/README.md)) |

## Hardware and prerequisites

**Board**: STM32F7508-DK, connected by the ST-LINK USB cable (flashing and virtual COM port, `/dev/ttyACM0`).

| Resource | Size / value |
|:--|:--|
| Core | Cortex-M7 at 216 MHz |
| Internal flash | 64 KB |
| DTCM | 64 KB |
| SRAM | 256 KB (framebuffer 480×272 RGB565) |
| QSPI NOR flash | 16 MB N25Q128A |

**Host**: Linux (developed on Ubuntu 22.04 under WSL2, board attached with usbipd).

| Tool | Version used |
|:--|:--|
| arm-none-eabi-gcc | 10.3.1 (10.3-2021.07) |
| CMake | 3.22.1 (minimum 3.21), Unix Makefiles |
| OpenOCD | 0.11.0 |
| Python | 3.10.12 |
| pyserial / pytest / textual / PyYAML | 3.5 / 9.0.3 / 8.2.8 / 5.4.1 |

Toolchain flags: `-mcpu=cortex-m7 -mthumb`, `-nostdlib -ffreestanding`, `-O2`, `--gc-sections`.

## Installation and configuration

```sh
git clone --recursive git@github.com:zkariae/stm32f7508-dk-baremetal.git
git submodule update --init      # for an existing clone
sudo apt install gcc-arm-none-eabi cmake openocd python3-pip
python3 -m pip install pyserial pytest textual pyyaml
sudo usermod -aG plugdev,dialout $USER
```

`plugdev` allows flashing the ST-LINK without `sudo`; `dialout` gives access to the serial port. Log out and in again for the groups to apply.

## Getting started

```sh
cmake --preset stm32f7508-dk                              # configure once
cmake --build --preset stm32f7508-dk                      # build all images
cmake --build --preset stm32f7508-dk --target 01-blink-flash
```

Outputs are in `work/build/stm32f7508-dk/<image>/`. Targets per image: `<image>`, `<image>-flash`, `-dfu`, `-size`, `-disasm`; plus `reset`, `format` and `documentation`.

Open a terminal on the board (Ctrl-] to quit; one program on the port at a time):

```sh
python3 -m serial.tools.miniterm /dev/ttyACM0 115200 --eol CRLF --echo
```

Run the tests and the TUI:

```sh
python3 -m pytest tests/host/hil              # flashes hil-bench, then runs the suite on the board
python3 -m pytest tests/host/hil -m unit      # without the board
python3 tests/tui/hil_tui.py                  # run from the repository root
```

![Home screen of the TUI, connected to the board](docs/images/tui_home.svg)

More details: [HIL tests](tests/host/hil/run_tests.md), [UART RX checks](tests/host/rx_check/run_tests.md), [TUI guide](tests/tui/hil_tui.md) and [TUI README](tests/tui/README.md).

## Demonstrations

### UART tests T1–T8

The UART receive driver is checked by eight tests, T1 to T8: nominal and burst reception, framing error, wrong baud rate, hardware overrun, buffer overflow, no interrupt storm, and flush. The goal of these eight tests is to ensure that the serial link between the PC and the STM32, which carries the HIL protocol, works correctly and meets its specification. Recorded with VHS from [docs/hil_tui_test_uart.tape](docs/hil_tui_test_uart.tape), step captions from [docs/hil_tui_test_uart.ass](docs/hil_tui_test_uart.ass).

![UART tests T1–T8 run from the TUI, with their Purpose window](docs/hil_tui_test_uart.gif)

### QSPI flash from the TUI commands

The N25Q128A QSPI flash is driven from the TUI Commands tab, in free form. The goal of this demo is to read the flash ID, then erase, write and read back data inside the allocated test area (0x00FF0000–0x00FFFFFF); `QSPI_ERASE` and `QSPI_WRITE` outside this area are refused with `INVALID_ARGUMENT`. Recorded with VHS from [docs/hil_tui_test_qspi.tape](docs/hil_tui_test_qspi.tape), step captions from [docs/hil_tui_test_qspi.ass](docs/hil_tui_test_qspi.ass).

![QSPI commands sent from the TUI, the data read back shown as text](docs/hil_tui_test_qspi.gif)

### LCD drawing from the TUI commands

The LCD is driven from the TUI Commands tab, in free form. The goal of this demo is to draw a scene on the LCD (title, sun, clouds, house, tree and grass) with 89 requests (`LCD_INIT`, then `LCD_FILL`, `LCD_TEXT`, `LCD_LINE` and `LCD_CIRCLE`), then read pixels back from the framebuffer with 4 `LCD_PIXEL` requests. The TUI part is recorded with VHS from [docs/hil_tui_test_draw.tape](docs/hil_tui_test_draw.tape), the board with a phone camera and OBS; both are synchronised side by side, played 1.25× faster, and the GIF opens on the final result.

![LCD scene drawn from the TUI commands, filmed on the board](docs/hil_tui_test_draw.gif)

### Touch test

The TUI runs `cases/test_touch.py` with the operator option (`HIL_OPERATOR=1`) while a phone camera films the board. The operator touches 5 random target circles shown on the LCD, each reported PASS with the measured distance, then draws on the screen for `test_touch_draw`. Recorded with OBS.

![Touch test run from the TUI, filmed with a phone camera](docs/hil_tui_test_touch.gif)

### Test report export

Two pytest files, `test_led.py` and `test_smoke.py`, are marked in the TUI Tests tab and run on the board (14 tests). The goal of this demo is to keep a record of a run: Export writes `report.md` and `report.html` in the run folder and shows the path of `report.md`; the report is then read in the terminal, from the verdict and the totals down to the outcome of each test. Recorded with VHS from [docs/hil_tui_export.tape](docs/hil_tui_export.tape), played 1.5× faster.

![A short pytest run, its Export, and report.md read in the terminal](docs/hil_tui_export.gif)

## Roadmap

- [ ] Bootloader update over DFU
- [ ] MCP server for the HIL bench (Model Context Protocol: let an AI assistant drive and read the board through the bench commands)
- [ ] High-speed memory dump over Ethernet (the board has an RJ45 port; today `QSPI_DUMP` is limited by the 115200-baud UART)
- [ ] Multi-touch: report all FT5336 points (up to 5) in `TOUCH_READ`
- [ ] External SDRAM (FMC) for a double-buffered framebuffer
- [ ] DMA2D (Chrom-ART) acceleration for LCD fills and copies
- [ ] microSD card driver (SDMMC) and file system
- [ ] Audio output through the WM8994 codec (SAI)

## License

MIT, see [LICENSE](LICENSE). The font glyphs (JetBrains Mono) are under the SIL Open Font License 1.1: [stm32f7508-dk/board/common/font/OFL.txt](stm32f7508-dk/board/common/font/OFL.txt).

## Author

Z. BEN-AKKA — GitHub [@zkariae](https://github.com/zkariae).
