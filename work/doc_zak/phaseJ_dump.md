<!-- SPDX-License-Identifier: MIT -->
<!--
****************************
\file       work/doc_zak/phaseJ_dump.md
\brief      Phase J: QSPI_DUMP, the DATA record and protocol 2.0.

\author     Z. BEN-AKKA
\version    1.0
\date       30/11/2026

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
| C7 | No regression | sha256 of the 15 images other than `hil-bench` unchanged; HIL, TUI and `unit` suites green; Jenkins check green |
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
tests/host/hil/unit/                 Fake firmware and adapter tests at major 2, DATA cases
tests/host/hil/cases/                expected.py, test_qspi.py
tests/host/tui/tests/                Banners of the fakes at major 2
tests/host/config/commands.yaml      QSPI_DUMP in the TUI catalogue
tests/host/qspi_dump/                qspi_dump.py (PC tool) and its unit tests
```

`QSPI_DUMP` (to be specified in `tests/protocol.md` section 6.27; section
6.27 "Future commands" becomes 6.28, no other section is renumbered):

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
| `CAPS` | `QSPI_DUMP` after `QSPI_WRITE`: 23 names; the pages are computed at J2 by replaying `Caps()` for IDs 1 to 65535 | QSPI commands kept together |
| Host | `Response.data`: the `DATA` fields, in order; `SUPPORTED_MAJOR = 2` | The TUI uses the same adapters |
| PC tool | `--addr`, `--len` (up to 16 MB), `--out file.bin` or a hexdump, `--port`; reset without flash, `HELLO`, `CAPS`, then requests of 4096 bytes with every check | Same layout as `rx_check/uart_rx_check.py` |

## 5. Sources

| Value | Source |
|:--|:--|
| Line of 128 bytes at most, printable ASCII | `tests/protocol.md` 1.16, section 2.2 |
| A new record type is a major change | `tests/protocol.md` 1.16, section 3.2 |
| One `RESULT` and one `END` per request | `tests/protocol.md` 1.16, section 5.2.1 |
| `QSPI_READ` limited to 32 bytes, flash of 16 MB, test area | `tests/protocol.md` 1.16, sections 6.6 and 6.8 |
| 115200 baud 8N1 | `tests/protocol.md` 1.16, section 2.1; `bench.yaml` |
| `hil-bench` text 21928 bytes at `a4d2f8e` | `phaseI_text.md` section 10.3 |
| Major check of the host | `adapters/board.py`, `SUPPORTED_MAJOR = 1` |

NOT VERIFIED on 30/11/2026:

| Item | Checked at |
|:--|:--|
| CRC-32 of `zlib.crc32`: reflected polynomial `0xEDB88320`, initial value and final XOR `0xFFFFFFFF` | J2, with a source |
| Duration of a dump of 4096 bytes on the board | J13, C5 |
| `CAPS` pages with 23 names, for every id | J2 |
| Every host test file whose fake banner has major 1 | J9 to J11 |

## 6. Issues and labels

| Issue | Content |
|:--|:--|
| To be created at J0, `enhancement` | J1 to J18, C1 to C9 |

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
- Reference of C7: `work/phaseJ_ref.sha256` (outside git), the 15 images
  other than `hil-bench` at `f7bddd5`. Check: `make clean`, `make all`, then
  `sha256sum -c --quiet work/phaseJ_ref.sha256`.
- At the start of each sub-step, `git fetch --prune` and
  `git log --oneline origin/phaseJ-dump/integration..origin/develop`.
- PC checks compile the real sources with gcc in a folder outside the
  repository.

## 8. Release

`v0.8.0`, `fw=2.0.0 proto=2.0`, if the tag is free when the release comes;
phase H also aims at `v0.8.0` or later. The tags are read again just before
the release. Steps, each at the developer's request: integration →
`develop`, `develop` → `main`, annotated tag on the merge commit of `main`,
issue closed by hand, `main` → `develop`.

## 9. Sub-steps

One file per sub-step, in this order. Every commit compiles. From J3 to J8,
the firmware and the host do not share a major version: the board checks
start at J8.

| # | File | Content | Criteria |
|:-:|:--|:--|:--|
| J0 | — | Integration branch pushed, issue, sha256 reference | C7 |
| J1 | `work/doc_zak/phaseJ_dump.md` 1.0 | This document | — |
| J2 | `tests/protocol.md` 1.17 | Protocol 2.0: `DATA`, section 6.27 `QSPI_DUMP`, `CAPS` example with 23 names | C1, C8 |
| J3 | `tests/firmware/hil_bench/inc/hil_protocol.h` | Constants; proto 2.0, fw 2.0.0 | C1 |
| J4 | `tests/firmware/hil_bench/inc/dispatch.h` | `DispatchDataBegin()` | — |
| J5 | `tests/firmware/hil_bench/dispatch.c` 1.1 | Request id kept, `DATA` begun | — |
| J6 | `tests/firmware/hil_bench/commands.c` 1.9 | `QspiDumpCmd`, CRC-32 | C2 to C5, C8 |
| J7 | `tests/host/hil/adapters/serial_adapter.py` | `Response.data`, order and id of `DATA` | C6 |
| J8 | `tests/host/hil/adapters/board.py` | `SUPPORTED_MAJOR = 2` | C6 |
| J9 | `tests/host/hil/unit/hil_fake.py` 1.1 | Major 2, `QSPI_DUMP` responder | C6 |
| J10 | `tests/host/hil/unit/test_serial_adapter.py` | Banner major 2, `DATA` cases | C6 |
| J11 | Each TUI test file with a major 1 banner (`test_session.py`, `test_ui_commands.py`, `test_report.py` to check) | Major 2; the other major of `test_session.py` becomes 3 | C7 |
| J12 | `tests/host/hil/cases/expected.py` 1.9 | `QSPI_DUMP` in the names, its limits | C8 |
| J13 | `tests/host/hil/cases/test_qspi.py` | `QSPI_DUMP` tests | C2 to C5 |
| J14 | `tests/host/config/commands.yaml` 1.7 | `QSPI_DUMP` in the TUI catalogue | C7 |
| J15 | `tests/host/qspi_dump/qspi_dump.py` 1.0 | PC tool | C9 |
| J16 | `tests/host/qspi_dump/test_qspi_dump.py` 1.0 | Tool tests on the fake firmware | C9 |
| J17 | `tests/host/hil/run_tests.md` | Use of the tool | — |
| J18 | `work/doc_zak/phaseJ_dump.md` 1.1 | Proofs | — |

## 10. Proofs

To be filled at J18.
