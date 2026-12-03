<!-- SPDX-License-Identifier: MIT -->
<!--
****************************
\file       tests/host/hil/run_tests.md
\brief      Commands to run the HIL protocol tests with pytest.

\author     Z. BEN-AKKA
\version    1.6
\date       03/12/2026

\details
  Lists the commands to run the pytest protocol tests of the hil-bench
  firmware, the options of the HIL bench plugin, the bench prerequisites, the
  outcomes of tests/protocol.md section 7.3, how to send requests by hand
  from a serial terminal and how to dump the QSPI flash with
  tests/host/qspi_dump/qspi_dump.py. Bench settings are in
  tests/host/config/bench.yaml, shared with the rx_check/ UART tests.

\section hil_run_tests_md_version_history Version history
| Version | Date       | Author      | Description      |
|:-------:|:----------:|:------------|:-----------------|
| 1.0     | 26/10/2026 | Z. BEN-AKKA | Initial version. |
| 1.1     | 26/10/2026 | Z. BEN-AKKA | Add the live display of make, TX and RX lines. |
| 1.2     | 26/10/2026 | Z. BEN-AKKA | Add manual requests from a serial terminal (miniterm). |
| 1.3     | 27/10/2026 | Z. BEN-AKKA | Add the marker runs and the LED requests; protocol 1.1 examples. |
| 1.4     | 28/10/2026 | Z. BEN-AKKA | Add the qspi marker run and the QSPI requests; protocol 1.2 examples. |
| 1.5     | 01/12/2026 | Z. BEN-AKKA | Protocol 2.0: QSPI_DUMP requests and the qspi_dump.py dump tool. |
| 1.6     | 03/12/2026 | Z. BEN-AKKA | Flash and reset through the CMake preset. |
****************************
-->

# Running the HIL protocol tests

All commands run from the repository root.

## Prerequisites

```bash
python3 -m pip install pyserial pyyaml pytest   # host dependencies (tests/host/hil/pyproject.toml)
```

- OpenOCD runs without sudo: the udev rule shipped with OpenOCD
  (`60-openocd.rules`) gives the ST-LINK to the `plugdev` group, and the user
  must be in `plugdev` (`id -nG`). The serial port must be readable by the
  user too (`ls -l /dev/ttyACM0`).
- The serial port is `serial.port` in `tests/host/config/bench.yaml`.

## Run all tests

```bash
python3 -m pytest tests/host/hil
```

The session flashes the hil-bench image (CMake target `hil-bench-flash`), resets the
board (target `reset`), waits for the readiness banner, then checks HELLO and
CAPS before the first test.

## Common runs

```bash
python3 -m pytest tests/host/hil -v                         # one line per test
python3 -m pytest tests/host/hil --log-cli-level=INFO       # show cmake commands, TX and RX lines
python3 -m pytest tests/host/hil --no-flash                 # test the image already on the board
python3 -m pytest tests/host/hil -m smoke                   # banner, HELLO and CAPS only
python3 -m pytest tests/host/hil -m protocol                # protocol.md conformance cases
python3 -m pytest tests/host/hil -m led                     # LED_SET and LED_GET
python3 -m pytest tests/host/hil -m qspi                    # QSPI_ID, QSPI_READ, QSPI_ERASE, QSPI_WRITE and QSPI_DUMP
python3 -m pytest tests/host/hil -m unit                    # adapters and the dump tool against a fake firmware, no board
python3 -m pytest tests/host/hil --port /dev/ttyACM1        # another serial port
python3 -m pytest tests/host/hil --junitxml=work/hil-results/junit.xml   # JUnit report
```

## Live display

`--log-cli-level=INFO` prints, under each test, the cmake commands run on the
board, every line sent to the firmware (`TX`) and every line received from it
(`RX`), decoded as text. A line that holds a byte outside 0x20-0x7E is shown
as escaped bytes, for example `TX  b'CMD id=20 command=HE\x7fLLO'`. The
OpenOCD output is not shown; it stays in `work/hil-results/pytest.log`
(`--log-cli-level=DEBUG` shows it too).

```text
10:42:01 RUN cmake reset
10:42:02 RX  READY name=hil-bench fw=2.0.0 proto=2.0 build=3a03de9 reset=PIN reset_flags=0x04000000
10:42:02 session started: READY name=hil-bench fw=2.0.0 proto=2.0 build=3a03de9 reset=PIN reset_flags=0x04000000
10:42:02 TX  CMD id=1 command=HELLO
10:42:02 RX  RESULT id=1 status=OK name=hil-bench proto=2.0 fw=2.0.0 build=3a03de9
10:42:02 RX  END id=1
```

## Manual requests

Requests can also be typed by hand in a serial terminal, with the hil-bench
image on the board:

```bash
python3 -m serial.tools.miniterm /dev/ttyACM0 115200 --eol CRLF --echo
```

`--eol CRLF` makes Enter send CR LF, `--echo` shows what is typed; Ctrl-]
quits. Run `cmake --build --preset stm32f7508-dk --target reset` in another
terminal to see the readiness banner.

```text
CMD id=6 command=HELLO
RESULT id=6 status=OK name=hil-bench proto=2.0 fw=2.0.0 build=bb11287
END id=6
CMD id=7 command=CMP start=0
RESULT id=7 status=ERR code=UNKNOWN_COMMAND
END id=7
CMD id=8 command=LED_SET state=on
RESULT id=8 status=OK state=on
END id=8
CMD id=9 command=LED_GET
RESULT id=9 status=OK state=on
END id=9
CMD id=10 command=LED_SET state=blink
RESULT id=10 status=ERR code=INVALID_ARGUMENT
END id=10
CMD id=11 command=QSPI_ID
RESULT id=11 status=OK jedec_id=0x0018BA20
END id=11
CMD id=12 command=QSPI_ERASE addr=0x00FF0000
RESULT id=12 status=OK
END id=12
CMD id=13 command=QSPI_READ addr=0x00FF0000 len=4
RESULT id=13 status=OK data=FFFFFFFF
END id=13
CMD id=14 command=QSPI_WRITE addr=0x00FF0000 data=0123abcd
RESULT id=14 status=OK
END id=14
CMD id=15 command=QSPI_READ addr=0x00FF0000 len=4
RESULT id=15 status=OK data=0123ABCD
END id=15
CMD id=16 command=QSPI_ERASE addr=0x00000000
RESULT id=16 status=ERR code=INVALID_ARGUMENT
END id=16
CMD id=17 command=QSPI_DUMP addr=0x00FF0000 len=40
DATA id=17 addr=0x00FF0000 data=0123ABCDFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFF
DATA id=17 addr=0x00FF0020 data=FFFFFFFFFFFFFFFF
RESULT id=17 status=OK len=40 crc32=0xA0A9BD69
END id=17
```

- Any id from 1 to 65535 is accepted: consecutive IDs are a host rule only.
- Every line must end with LF: a CR alone is an invalid byte, and the line
  is answered with `ERROR code=BAD_FRAME`.
- Backspace and the arrow keys send invalid bytes too (0x7F, ESC): after a
  typing error, end the line and type it again.
- QSPI_ERASE and QSPI_WRITE only accept the test area, `0x00FF0000` to
  `0x00FFFFFF`; the bytes of one write stay within a 256-byte page
  (`tests/protocol.md` section 6.6).
- QSPI_WRITE only changes bits from 1 to 0: erase the block with QSPI_ERASE
  before writing the same bytes again.
- QSPI_DUMP reads anywhere in the flash, 1 to 4096 bytes per request: the
  bytes come in DATA lines of 32 bytes before RESULT, whose `crc32` is the
  CRC-32 of zlib (`tests/protocol.md` section 6.27). In a terminal, keep to
  short lengths: 4096 bytes are 128 lines. To read more, use the dump tool below.
- Only one program can use the port: quit the terminal before running pytest
  or `rx_check/uart_rx_check.py`.
- With minicom (`minicom -D /dev/ttyACM0 -b 115200`), end each line with
  Ctrl-J (LF) instead of Enter, which sends CR only; turn local echo on with
  Ctrl-A E and hardware flow control off (Ctrl-A O, Serial port setup).

## Options

| Option | Default | Purpose |
|:--|:--|:--|
| `--port PORT` | `serial.port` in `bench.yaml` | Serial port |
| `--no-flash` | flash | Do not flash; with `expected_build: auto`, the last build is still expected |
| `--bench-config FILE` | `tests/host/config/bench.yaml` | Bench configuration |
| `--log-file FILE` | `work/hil-results/pytest.log` | Log of every serial line and cmake output |
| `--log-cli-level=INFO` | off | Show cmake commands, TX and RX lines live in the terminal |

```bash
# Serial port
python3 -m pytest tests/host/hil --port /dev/ttyACM1

# Test the image already on the board, without flashing
python3 -m pytest tests/host/hil --no-flash

# Bench configuration
python3 -m pytest tests/host/hil --bench-config path/to/my_bench.yaml

# Log file
python3 -m pytest tests/host/hil --log-file work/hil-results/run1.log

# Live display of cmake commands, TX and RX lines
python3 -m pytest tests/host/hil --no-flash --log-cli-level=INFO

# One test, by name
python3 -m pytest tests/host/hil -k test_hello_matches_banner

# Options combined
python3 -m pytest tests/host/hil -v --no-flash --port /dev/ttyACM1 --junitxml=work/hil-results/junit.xml

# List the tests without running them (no board needed)
python3 -m pytest tests/host/hil --collect-only -q

# List all options, the HIL bench ones under "HIL bench"
python3 -m pytest tests/host/hil --help
```

Bench settings used by these tests:

| Key | Default | Purpose |
|:--|:--|:--|
| `timeouts.startup` | `5.0` | Readiness banner after the reset (section 8.1) |
| `timeouts.response` | `2.0` | END of each request (section 8.1) |
| `timeouts.make` | `120.0` | One cmake call: flash or reset (key name kept from make) |
| `delays.port_open_settle` | `0.1` | After opening the port, and stale input drained before each reset |
| `hardware.reset_target` | `reset` | CMake target that resets the board |
| `firmware.expected_build` | `auto` | Build HELLO must report: `auto` (the flashed image), a value, or `null` to skip |
| `firmware.accept_build_mismatch` | `false` | `true` turns BUILD_MISMATCH into a logged warning |
| `results_dir` | `work/hil-results` | Folder of the log file, relative to the repository root |

## Outcomes

A failure message starts with the outcome of `tests/protocol.md` section 7.3:

| Outcome | Typical cause |
|:--|:--|
| `PROGRAMMING_FAILURE` | cmake failed: build error, ST-LINK not found, OpenOCD permission |
| `STARTUP_FAILURE` | No valid READY within 5 s: wrong image (for example uart-diag), wrong port |
| `INCOMPATIBLE_PROTOCOL` | The firmware's protocol major version is not 2 |
| `BUILD_MISMATCH` | HELLO build differs from `firmware.expected_build` |
| `UNSUPPORTED_COMMAND` | A test needs a command missing from CAPS |
| `UNEXPECTED_RESET` | A READY record during the session |
| `PROTOCOL_FAILURE` | Invalid record, wrong ID, ERROR record, or no END in time |
| `FUNCTIONAL_ERROR` | A command answered status=ERR or unexpected values |

## Exit codes

| Code | Meaning |
|:--:|:--|
| 0 | All selected tests passed |
| 1 | At least one test failed, or the board session could not start |
| 2 | Interrupted |
| 4 | Usage error, such as an invalid bench configuration |
| 5 | No test selected |

## Dump the QSPI flash

`tests/host/qspi_dump/qspi_dump.py` reads any part of the QSPI flash, up to
the whole 16 MB, into a binary or Intel HEX file. It needs a hil-bench image
at protocol 2.x on the board (CMake target `hil-bench-flash`) and a free serial port:
quit the TUI, miniterm or pytest first. The tool does not flash: it resets the
board (target `reset`), checks the banner, HELLO and CAPS, then sends QSPI_DUMP
requests of 4096 bytes and checks each answer (DATA addresses and lengths,
`len`, `crc32`) before writing it. The build on the board is not checked.

```bash
# The 64 KB test area, as a binary file
python3 tests/host/qspi_dump/qspi_dump.py --addr 0x00FF0000 --len 65536 --out work/qspi_test_area.bin

# The same, as Intel HEX: chosen by the .hex extension
python3 tests/host/qspi_dump/qspi_dump.py --addr 0x00FF0000 --len 65536 --out work/qspi_test_area.hex

# Intel HEX at the memory-mapped addresses of the STM32F7 (0x90000000 + flash address)
python3 tests/host/qspi_dump/qspi_dump.py --addr 0x00FF0000 --len 65536 --out work/qspi_test_area.hex --base 0x90000000

# A hexdump in the terminal, 4096 bytes at most
python3 tests/host/qspi_dump/qspi_dump.py --addr 0x00FF0000 --len 64

# The whole flash (about 80 minutes)
python3 tests/host/qspi_dump/qspi_dump.py --out work/qspi_full.bin
```

At 115200 baud, 4096 bytes take about 1.2 s: 64 KB take about 19 s and
16 MB about 80 minutes. When stderr is a terminal, one line shows the bytes
read, the percentage and the time left. The last line gives the bytes read,
the duration and the CRC-32 of the whole dump:

```text
65536 bytes from 0x00FF0000 in 18.9 s, crc32=0xB4910D76
```

| Option | Default | Purpose |
|:--|:--|:--|
| `--addr ADDR` | `0x0` | First flash address, decimal or `0x…` |
| `--len LEN` | `0x1000000` | Bytes to read; `--addr` + `--len` stays within the 16 MB |
| `--out FILE` | hexdump | Output file; without it, a hexdump of 4096 bytes at most |
| `--format bin\|hex` | from the extension | `hex` for a `.hex` file, otherwise `bin` |
| `--base ADDR` | `0x0` | Added to the flash addresses in an Intel HEX file |
| `--port PORT` | `serial.port` in `bench.yaml` | Serial port |
| `--bench-config FILE` | `tests/host/config/bench.yaml` | Bench configuration |

The tool stops at the first block that fails. The file then holds every
checked byte before it (an Intel HEX file still ends with its end-of-file
record), and the message gives the options that read the rest:

```text
Dump stopped: FUNCTIONAL_ERROR: RESULT fields ... at 0x00FF2000
work/qspi_test_area.bin holds the 8192 bytes before 0x00FF2000
Resume with: --addr 0x00FF2000 --len 57344
```

| Exit code | Meaning |
|:--:|:--|
| 0 | Dump complete |
| 1 | Wrong or refused dump: a block failed its checks or answered `status=ERR` |
| 2 | Usage or configuration error, or an output file that cannot be created |
| 3 | Bench error: port busy, reset, banner, protocol failure or timeout, QSPI_DUMP not in CAPS |

An Intel HEX file has 16 data bytes per line. A line such as
`:10FFF000FFFFFFFFFFFFFFFFFFFFFFFFFF5512485F` reads: `10` data bytes (16),
`FFF0` the low 16 bits of the address, `00` a data record, the 16 bytes, then
the checksum `5F`. The high 16 bits come from the last extended linear address
record before it, `:0200000400FFFB` (`00FF`), so this line starts at
`0x00FFFFF0`. The file ends with `:00000001FF`.
