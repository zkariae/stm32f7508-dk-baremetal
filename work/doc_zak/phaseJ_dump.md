<!-- SPDX-License-Identifier: MIT -->
<!--
****************************
\file       work/doc_zak/phaseJ_dump.md
\brief      Phase J: QSPI_DUMP, the DATA record and protocol 2.0.

\author     Z. BEN-AKKA
\version    1.1
\date       01/12/2026

\details
  Reference document of phase J. It records the acceptance criteria, the
  design choices, the values with their sources, the working rules and the
  ordered sub-steps, so that the work can be resumed without any other
  context. Progress is tracked by the GitHub issue of section 6, not in this
  file.

\section phaseJ_dump_md_version_history Version history
| Version | Date       | Author      | Description      |
|:-------:|:----------:|:------------|:-----------------|
| 1.0     | 30/11/2026 | Z. BEN-AKKA | Initial version. |
| 1.1     | 01/12/2026 | Z. BEN-AKKA | Steps as done, sources checked, proofs of C1 to C9, exceptions and next phase. |
****************************
-->

# Phase J — QSPI_DUMP and protocol 2.0

## 1. Purpose

`QSPI_READ` returns 32 bytes at most per request (`tests/protocol.md`
section 6.8): reading a zone of the QSPI flash takes one request per 32
bytes. Phase J adds to `hil-bench` a command, `QSPI_DUMP`, that reads up to
4096 bytes in one request and sends them on several lines, then a PC tool
and host tests that use it.

Section 5.2.1 allows one `RESULT` per request, and section 3.2 makes any new
record type a major change. `QSPI_DUMP` therefore brings a new record type,
`DATA`, and the protocol goes from **1.6 to 2.0** (`fw=2.0.0`).

The brief of the phase said "1.4 to 2.0"; the protocol was already 1.6 at
`v0.7.0` (develop `f7bddd5`).

Out of scope: writing more than 32 bytes per request, a dump longer than
4096 bytes in one request, binary payloads, compression.

## 2. Acceptance criteria

The criteria are set on 30/11/2026. No criterion is added without an
explicit decision of the developer. The proofs will be in section 10.

| # | Criterion | Proof |
|:-:|:--|:--|
| C1 | The `DATA` record and `QSPI_DUMP` are specified before any code (section 6.1) | `tests/protocol.md` 1.17 merged before the firmware |
| C2 | The bytes of `QSPI_DUMP` are those of `QSPI_READ` on the same zone | pytest on the board, lengths 1, 31, 32, 33, 4096 and the end of the flash |
| C3 | `crc32` of `RESULT` is `zlib.crc32` of the received bytes; the `DATA` addresses follow each other | pytest on the board |
| C4 | A rejected request sends no `DATA` and changes nothing | pytest on the board |
| C5 | The longest dump (4096 bytes) ends within the 2 s timeout | Duration read in `work/hil-results/pytest.log` |
| C6 | The host rejects a `DATA` with another id, a `DATA` after `RESULT`, and a firmware of major 1 | `unit` tests, without the board |
| C7 | No regression | sha256 of the 18 images other than `hil-bench` unchanged; HIL, TUI and `unit` suites green; Jenkins check green |
| C8 | `CAPS` returns 23 names; `hil-bench` stays below 64 KB of internal flash | pytest, size |
| C9 | The PC tool dumps the 64 KB test area, equal to the `QSPI_READ` bytes | Run by the developer, files compared |

## 3. Constraints

| Constraint | Consequence |
|:--|:--|
| A line is 128 bytes at most (section 2.2), printable ASCII | 32 bytes per `DATA` line, in hexadecimal: the longest line is 99 bytes |
| 115200 baud 8N1: 11520 bytes per second | 128 lines of 101 bytes (CRLF included) take about 1.12 s: 4096 bytes fit in the 2 s timeout |
| The host keeps one major version (section 3.4) | The adapters go to major 2 with the firmware; between the two, the board answers `INCOMPATIBLE_PROTOCOL` |
| No libgcc: no 64-bit division | CRC-32 computed bit by bit with 32-bit operations |
| The `TOUCH_DRAW` mode is polled when no UART byte waits | Not polled during a dump; section 8.2 holds, since the host sends nothing before `END` |
| Phase H ports the adapters to `zkariae/hil-host` with major 1 and aims at `v0.8.0` | Phase H is told before the release, with the developer's consent |
| `make documentation` removes `work/doc`, including `work/doc/ref` | Not run in this phase |
| The board and its port serve Jenkins and the developer in turn | During a build, TUI and miniterm closed |

## 4. Architecture

```text
tests/protocol.md                    Protocol 2.0: DATA record (sections 2.3, 5.2), section 6.27 QSPI_DUMP
tests/firmware/hil_bench/
├── inc/hil_protocol.h               DATA, QSPI_DUMP, crc32, limits; proto 2.0, fw 2.0.0
├── inc/dispatch.h, dispatch.c       DispatchDataBegin(): DATA id=<id of the request>
└── commands.c                       QspiDumpCmd, after QSPI_WRITE in the table
tests/host/hil/adapters/             serial_adapter.py (Response.data), board.py (major 2)
tests/host/hil/unit/                 hil_fake.py (major 2, QSPI_DUMP from a fake flash),
                                     test_serial_adapter.py (DATA cases), test_qspi_dump.py (PC tool)
tests/host/hil/cases/                expected.py, test_qspi.py, test_smoke.py (major 2)
tests/host/hil/run_tests.md          QSPI_DUMP requests and the PC tool
tests/host/tui/tests/                test_session.py, test_ui_commands.py: banners of the fakes at major 2
tests/host/tui/README.md             No fixed protocol version; DATA lines in the UART monitor
tests/host/config/commands.yaml      QSPI_DUMP in the TUI catalogue
tests/host/qspi_dump/qspi_dump.py    PC tool
```

`QSPI_DUMP` (`tests/protocol.md` section 6.27; "Future commands" became
section 6.28, no other section was renumbered):

```text
CMD id=7 command=QSPI_DUMP addr=0x00FF0000 len=40
DATA id=7 addr=0x00FF0000 data=<64 hexadecimal digits>
DATA id=7 addr=0x00FF0020 data=<16 hexadecimal digits>
RESULT id=7 status=OK len=40 crc32=0x<8 hexadecimal digits>
END id=7
```

| Item | Choice | Reason |
|:--|:--|:--|
| Arguments | `addr` as in section 6.6; `len` 1 to 4096; `addr + len` at most `0x01000000`; the whole flash can be read | Same rules as `QSPI_READ` |
| Order | `DATA` lines, then `RESULT`, then `END` (decided on 30/11/2026) | `RESULT` can report an error found during the reading |
| `DATA` | `id`, `addr` of its first byte, `data` of 32 bytes; the last line may be shorter | 99 bytes at most; the host checks that the addresses follow each other |
| `RESULT` OK | `len` sent, `crc32` (CRC-32 IEEE, as `zlib.crc32`) | Integrity of the whole dump |
| Errors | `INVALID_ARGUMENT` before any `DATA`; `DEVICE_TIMEOUT`, possibly after some `DATA`; `BAD_REQUEST` | Checks first, then the reading |
| Timeout | 2 s (decided on 30/11/2026) | 4096 bytes take about 1.12 s; `bench.yaml` unchanged |
| Firmware | `dispatch.c` keeps the request id; `DispatchDataBegin()` starts a `DATA`; the handler reads 32 bytes with `QspiRead`, sends the line, updates the CRC | The `CommandRun` signature of the 22 other handlers stays |
| `CAPS` | `QSPI_DUMP` after `QSPI_WRITE`: 23 names in pages of 8, 7 and 8, found by replaying `Caps()` for IDs 1 to 65535 | QSPI commands kept together |
| Host | `Response.data`: the `DATA` fields, in order; `SUPPORTED_MAJOR = 2` | The TUI uses the same adapters |
| PC tool | `--addr`, `--len` (up to 16 MB), `--out` (binary, or Intel HEX for a `.hex` name or `--format hex`; without it a hexdump of 4096 bytes at most), `--base` (added to the Intel HEX addresses, default 0: flash addresses), `--port`, `--bench-config`. Reset without flash, `HELLO`, `CAPS` with `QSPI_DUMP` required, then requests of 4096 bytes with every check; each checked block is written at once. It stops at the first wrong block and prints the options that read the rest. Exit status 0 complete, 1 wrong dump, 2 usage, 3 bench | Same layout as `rx_check/uart_rx_check.py`; Intel HEX added at the developer's request on 01/12/2026 |

## 5. Sources

| Value | Source |
|:--|:--|
| Line of 128 bytes at most, printable ASCII | `tests/protocol.md` 1.16, section 2.2 |
| A new record type is a major change | `tests/protocol.md` 1.16, section 3.2 |
| One `RESULT` and one `END` per request | `tests/protocol.md` 1.16, section 5.2.1 |
| `QSPI_READ` limited to 32 bytes, flash of 16 MB, test area | `tests/protocol.md` 1.16, sections 6.6 and 6.8 |
| 115200 baud 8N1 | `tests/protocol.md` 1.16, section 2.1; `bench.yaml` |
| `hil-bench` text 21928 bytes at `a4d2f8e` | `phaseI_text.md` section 10.3 |
| Major check of the host before the phase | `adapters/board.py`, `SUPPORTED_MAJOR = 1` (now 2) |

The items NOT VERIFIED on 30/11/2026, as checked during the phase:

| Item | Result | Source or proof |
|:--|:--|:--|
| CRC-32 of `zlib.crc32` | Reflected polynomial `0xEDB88320`, initial value and final XOR `0xFFFFFFFF`; 256 × `FF` gives `0xFEA8A821`, 4096 × `FF` gives `0xF154670A` | RFC 1952 section 8 ([N9] of `tests/protocol.md`); values compared with `zlib` on the PC and on the board |
| Duration of a dump of 4096 bytes | 1.164 s (01/12, 10:49), 1.153 s (01/12, 15:05) | `test_qspi_dump_duration`, `work/hil-results/pytest.log` |
| `CAPS` pages with 23 names | 8 + 7 + 8; the longest line is 124 bytes at id 2 and 128 bytes at id 65535 | Replay of `Caps()` for IDs 1 to 65535 on the PC |
| Host test files whose fake banner had major 1 | `unit/hil_fake.py`, `tui/tests/test_session.py`, `tui/tests/test_ui_commands.py`, and `cases/test_smoke.py` (found by the first board run); `test_report.py` had none | TUI, `unit` and board runs |

## 6. Issues and labels

| Issue | Content |
|:--|:--|
| #152, `enhancement` | Phase J, C1 to C9 |

Each pull request carries its label and `Refs #n`. The issue is closed by
hand with a comment, after the tag.

## 7. Working rules

The rules of `ci/README.md` section 9 apply, with these additions:

- One file per sub-branch `phaseJ-dump/<task>`, made from the integration
  branch `phaseJ-dump/integration` just merged. Pull requests pass one at a
  time; the developer merges.
- The plan of each sub-step is validated before its sub-branch exists. The
  result is shown before the commit.
- The developer runs every check on the board. A check counts as passed once
  its output has been pasted or its run folder has been read. Any pytest on
  `tests/host/hil`, even `--collect-only`, empties
  `work/hil-results/pytest.log`: the board proofs are read first.
- Reference of C7: `work/phaseJ_ref.sha256` (outside git), the 18 images
  other than `hil-bench` at `f7bddd5`. Check: `make clean`, `make all`, then
  `sha256sum -c --quiet work/phaseJ_ref.sha256`.
- At the start of each sub-step, `git fetch --prune` and
  `git log --oneline origin/phaseJ-dump/integration..origin/develop`.
- PC checks compile the real sources with gcc in a folder outside the
  repository.

Exceptions validated by the developer:

- **One pull request for the whole phase** (30/11/2026): the sub-branches are
  stacked, one file and one commit each, and a single pull request
  `phaseJ-dump/proofs` → `phaseJ-dump/integration` follows J18.
- **Commits in a row** (01/12/2026): from `board.py` to `test_smoke.py`, the
  host is at major 2 while the fake banners are still at major 1, so the
  `unit` and TUI suites stay red until the last of these commits. They are
  committed one after the other, each checked once the row is complete.

Lesson: `hil_protocol.h`, `commands.yaml`, `expected.py` and `test_catalog.py`
are tied, as are the major version and every fake banner. A step that changes
one file can turn another suite red: totals are measured before they are
announced.

## 8. Release

`v0.8.0`, `fw=2.0.0 proto=2.0`, if the tag is free when the release comes;
phase H also aims at `v0.8.0` or later. The tags are read again just before
the release. Steps, each at the developer's request: integration →
`develop`, `develop` → `main`, annotated tag on the merge commit of `main`,
issue closed by hand, `main` → `develop`.

## 9. Sub-steps

The sub-steps as done, one file and one commit each, every commit compiling,
on stacked sub-branches `phaseJ-dump/<branch>`. `commands.yaml` and
`expected.py` moved up before `board.py`: `test_catalog.py` ties them to
`hil_protocol.h`, so the TUI suite stayed red until both were in. The other
major of `test_session.py` became 1.6 (the `hil-bench` of `v0.7.0`) instead of
the planned 3.0. The board checks started once `board.py` and the fake banners
were at major 2.

| # | Branch | File | Commit | Content | Criteria |
|:-:|:--|:--|:--|:--|:--|
| J0 | `integration` | — | `f7bddd5` | Integration branch pushed, issue #152, sha256 reference | C7 |
| J1 | `plan` | `work/doc_zak/phaseJ_dump.md` 1.0 | `c848206` | This document | — |
| J2 | `protocol` | `tests/protocol.md` 1.17 | `c5adf55` | Protocol 2.0: `DATA`, section 6.27 `QSPI_DUMP`, `CAPS` example with 23 names | C1, C8 |
| J3 | `hil-protocol` | `tests/firmware/hil_bench/inc/hil_protocol.h` 1.14 | `15acb10` | Constants; proto 2.0, fw 2.0.0 | C1 |
| J4 | `dispatch-h` | `tests/firmware/hil_bench/inc/dispatch.h` 1.1 | `9e6a334` | `DispatchDataBegin()` | — |
| J5 | `dispatch-c` | `tests/firmware/hil_bench/dispatch.c` 1.1 | `7a0a177` | Request id kept, `DATA` begun | — |
| J6 | `commands` | `tests/firmware/hil_bench/commands.c` 1.9 | `6a5971d` | `QspiDumpCmd`, CRC-32 | C2 to C5, C8 |
| J7 | `serial-adapter` | `tests/host/hil/adapters/serial_adapter.py` 1.4 | `2ec889c` | `Response.data`, order and id of `DATA` | C6 |
| J8 | `commands-yaml` | `tests/host/config/commands.yaml` 1.7 | `404aa13` | `QSPI_DUMP` in the TUI catalogue | C7 |
| J9 | `expected` | `tests/host/hil/cases/expected.py` 1.9 | `83d3269` | `QSPI_DUMP` in the names, its limits | C8 |
| J10a | `board` | `tests/host/hil/adapters/board.py` 1.1 | `97725ac` | `SUPPORTED_MAJOR = 2` | C6 |
| J10b | `hil-fake` | `tests/host/hil/unit/hil_fake.py` 1.1 | `97a935e` | HELLO of the fake at 2.0 | C6 |
| J10c | `test-session` | `tests/host/tui/tests/test_session.py` 1.1 | `f748715` | Banner 2.0; other major 1.6 | C6, C7 |
| J10d | `test-ui-commands` | `tests/host/tui/tests/test_ui_commands.py` 1.5 | `5644f70` | Banner and HELLO 2.0 | C7 |
| J10e | `test-smoke` | `tests/host/hil/cases/test_smoke.py` 1.2 | `362a646` | Major 2 in the banner | C7 |
| J11 | `hil-fake-dump` | `tests/host/hil/unit/hil_fake.py` 1.2 | `29d9a59` | `QSPI_DUMP` answered from a fake flash | C6 |
| J12 | `test-serial-adapter` | `tests/host/hil/unit/test_serial_adapter.py` 1.1 | `2721afc` | Banner 2.0, `DATA` cases | C6 |
| J13 | `test-qspi` | `tests/host/hil/cases/test_qspi.py` 1.1 | `ccb3db9` | `QSPI_DUMP` tests on the board | C2 to C5 |
| J14 | `qspi-dump-tool` | `tests/host/qspi_dump/qspi_dump.py` 1.0 | `26bf75a` | PC tool, binary and Intel HEX | C9 |
| J15 | `test-qspi-dump` | `tests/host/hil/unit/test_qspi_dump.py` 1.0 | `2f42621` | Tool tests on the fake firmware | C9 |
| J16 | `run-tests` | `tests/host/hil/run_tests.md` 1.5 | `2d5c196` | `QSPI_DUMP` requests, use of the tool | — |
| J17 | `tui-readme` | `tests/host/tui/README.md` 1.5 | `61c4371` | No fixed protocol version; `DATA` lines in the monitor | — |
| J18 | `proofs` | `work/doc_zak/phaseJ_dump.md` 1.1 | this commit | Proofs | — |

### 9.1 Open points

- `test_responsiveness.py::test_gap_over_a_fake_full_suite` depends on the
  load of the PC: it failed once at 0.617 s (limit 0.5 s), then passed three
  runs in a row. To watch; not changed in this phase.
- The result pane of the TUI shows the `RESULT` fields of `QSPI_DUMP` only;
  the `DATA` lines are in the UART monitor. Showing them in the pane is a
  possible later step.
- Phase H (`zkariae/hil-host`) carries the adapters at major 1 and aims at
  `v0.8.0`: it is told of major 2 and `Response.data` with the developer's
  consent.
- Hardware failure in the middle of a dump (`DEVICE_TIMEOUT` after `DATA`) is
  tested on the PC build only, not on the board.

## 10. Proofs

Board proofs are runs of the developer, read in
`work/hil-results/pytest.log` or pasted; PC proofs were run without the
board. Final runs on 01/12/2026, build `61c4371` (`fw=2.0.0 proto=2.0`).

| # | Proof |
|:-:|:--|
| C1 | `tests/protocol.md` 1.17 (`c5adf55`) committed before the first firmware commit (`15acb10`) |
| C2 | `test_qspi_dump_matches_read` on the board: 1, 31, 32, 33 and 4096 bytes equal to `QSPI_READ`; `test_qspi_dump_flash_end`, `test_qspi_dump_outside_test_area`, `test_qspi_dump_written_bytes` |
| C3 | Every board dump goes through `dumped()` of `test_qspi.py`: `DATA` addresses that follow each other, 32 bytes a line, `len`, `crc32` equal to `zlib.crc32` |
| C4 | `test_qspi_dump_invalid`, 11 cases: `INVALID_ARGUMENT`, no `DATA`, HELLO still answered |
| C5 | 4096 bytes in 1.164 s (10:49) and 1.153 s (15:05), below the 2 s timeout |
| C6 | `unit`: `test_serial_adapter.py` rejects a `DATA` with another id, a `DATA` after `RESULT`, a `DATA` without id first and a reserved key; `test_session.py` refuses the 1.6 banner of `v0.7.0` |
| C7 | `make clean`, `make all`: no warning, the 18 other images equal to `work/phaseJ_ref.sha256`. Board: `python3 -m pytest tests/host/hil`, 376 passed and 8 skipped (the operator tests) in 89.61 s. `unit`: 92 passed. TUI: 444 passed, 27 deselected (the `@board` tests) in 202 s. Jenkins: the check of the pull request |
| C8 | `test_caps_lists_expected_commands`: 23 names. `hil-bench` text 22396 bytes (21928 before), below 64 KB |
| C9 | `qspi_dump.py --addr 0x00FF0000 --len 65536`: `.bin` and `.hex` of the test area, `crc32=0xB4910D76`, the Intel HEX lines checked by hand (`:10FFF000…5512485F` at `0x00FFFFF0`). Miniterm: `QSPI_DUMP len=40` gives `crc32=0xA0A9BD69` as in `run_tests.md`. 42 `unit` tests of the tool, 10 mutants killed |

C9 limit: the tool's file was not compared byte by byte with a series of
`QSPI_READ`. The equality of `QSPI_DUMP` and `QSPI_READ` is proved by C2, and
the file by its CRC-32 and the checks of each block.

## 11. Next phase

Reading the 16 MB takes about 80 minutes at 115200 baud. The next phase adds
Ethernet: the LAN8742A PHY in RMII, RJ45 connector CN9 (UM2470 section 4.12).
The UART keeps the commands and UDP becomes the bulk data channel. A
feasibility step comes first: PHY link, ARP, then a UDP echo through WSL2.
Risks: inbound UDP through the WSL2 NAT, Ethernet DMA buffers (the SRAM holds
the framebuffer), RMII pins shared with other functions.
