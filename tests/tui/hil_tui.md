<!-- SPDX-License-Identifier: MIT -->
<!--
****************************
\file       tests/tui/hil_tui.md
\brief      Commands and keys of the HIL bench TUI, and its pytest event stream.

\author     Z. BEN-AKKA
\version    1.12
\date       17/12/2026

\section tui_hil_tui_md_version_history Version history
| Version | Date       | Author      | Description      |
|:-------:|:----------:|:------------|:-----------------|
| 1.0     | 09/11/2026 | Z. BEN-AKKA | Initial version. |
| 1.1     | 09/11/2026 | Z. BEN-AKKA | Add the event stream of the hil_events pytest plugin. |
| 1.2     | 10/11/2026 | Z. BEN-AKKA | Fix the JUnit counting rule: a call and teardown failure counts once in tests. |
| 1.3     | 10/11/2026 | Z. BEN-AKKA | Add the Tests tab: keys, runs and the board state after a run. |
| 1.4     | 11/11/2026 | Z. BEN-AKKA | Fix the JUnit counting rule of a teardown error: it changed in pytest 9.1. |
| 1.5     | 11/11/2026 | Z. BEN-AKKA | Add the Export key and the report of a run. |
| 1.6     | 13/11/2026 | Z. BEN-AKKA | Add the dialog look, the command palette and the progress box. |
| 1.7     | 17/11/2026 | Z. BEN-AKKA | Add Disconnect to the keys under the Connection box. |
| 1.8     | 23/11/2026 | Z. BEN-AKKA | Add the Options window and the operator tests. |
| 1.9     | 02/12/2026 | Z. BEN-AKKA | Add the Purpose window and the TX/RX only view of the monitor. |
| 1.10    | 03/12/2026 | Z. BEN-AKKA | RUN cmake records in the event stream. |
| 1.11    | 04/12/2026 | Z. BEN-AKKA | The TUI is in tests/tui; its catalogue, run options and purposes in tests/tui/config. |
| 1.12    | 17/12/2026 | Z. BEN-AKKA | The Export box names the report; Quit offers to save an unsaved report. |
****************************
-->

# hil_tui.py

Close miniterm, minicom and any other program on the port first: only one
program may hold it.

## Launch

| Command | Effect |
|:--|:--|
| `python3 tests/tui/hil_tui.py` | Opens the TUI on the port of `bench.yaml` and connects |
| `python3 tests/tui/hil_tui.py --port /dev/ttyACM1` | Uses another serial port |
| `python3 tests/tui/hil_tui.py --bench FILE` | Uses another bench configuration (default `tests/host/config/bench.yaml`) |
| `python3 tests/tui/hil_tui.py --catalog FILE` | Uses another command catalogue (default `tests/tui/config/commands.yaml`) |
| `python3 tests/tui/hil_tui.py --help` | Shows the options |

`--port` changes the port of the TUI session only: the T1–T8 and pytest runs
open the port of `bench.yaml`.

The script runs from any folder. Exit code 0 after Quit; exit code 2 with one
line on stderr when Textual is missing, `bench.yaml` is unusable or the
catalogue is invalid. Install Textual with
`python3 -m pip install --user textual==8.2.8`.

## Keys

| Key | Action |
|:--|:--|
| F5 or ctrl+n | Connect: reset, banner, HELLO and CAPS |
| F6 or ctrl+b | Disconnect: closes the port, no reset |
| F7 or ctrl+r | Recover after a lost session or an unknown image |
| F2 or ctrl+t | Shows or hides the monitor |
| F8 or ctrl+s | Switches the monitor between all lines and TX/RX only |
| F3 or ctrl+o | Switches between the Commands and Tests tabs |
| F4 or ctrl+y | Export: writes the report of the last run |
| ctrl+q or ctrl+l | Quit and free the port; asks first during a run, or to save an unsaved report (see Report) |
| ctrl+p | Command palette of Textual: change the theme, show the keys |
| Enter in a field | Sends the command, as the Send button does |
| Space in the test tree | Marks or unmarks a test, a file or a family |
| Enter in the test tree | Opens or closes a node |
| p in the test tree | Purpose of the T1–T8 test or family under the cursor |
| Escape or Enter in the Purpose window | Closes it |
| Escape in a confirmation | Answers No; in the save question on Quit, stays in the TUI |
| Escape in the Options window | Cancels; Enter in a field is OK |
| Escape or Enter in a progress box | Closes a box that does not close by itself |

The VS Code terminal keeps F5, F6 and ctrl+q: use the ctrl keys there.

## Look

The TUI opens in the style of dialog(1): a light grey background, titles
and gauges in blue. The named colours of the panes go through the ANSI
palette of the theme, so they stay readable on the grey. A confirmation is
a box without a frame on a darkened screen; No keeps the focus, Yes in the
save question on Quit.

ctrl+p, then Theme, offers the Textual themes. A dark theme brings back
the Textual palette; the dialog theme comes back at the next launch.

## Progress box

A small box centred on a dimmed screen follows the Export and a lost
connection.

| Event | Box |
|:--|:--|
| Export | "Export": the gauge goes to 25, 50, 75 and 100% as the report is built, then written. `Export done: <path>/report.md` closes after 2.5 s, the path relative to the repository; `Export failed: <error>` stays until Escape |
| Session lost or port lost | "Connection": a block moves to and fro. F7/ctrl+r (Recover), F5/ctrl+n (Connect) and F6/ctrl+b (Disconnect) still work under the box; Disconnect also closes it |
| Connected again | "Connection back" at 100%, closes after 2 s |

There are never two boxes: a new event replaces the content of the open
one. Disconnect closes the Connection box and opens none; a busy port and
the port released for a run show no box.
The message line under the box keeps the details.

## Tests tab

The tree lists the pytest files and tests of `tests/host/hil`, T1-T8 of
`uart_rx.yaml` and the scenarios of `tests/tui/scenarios/`, read again on
Refresh. A run covers one family; "Will run" shows what Run starts.
At 80×24 with the monitor shown, the monitor covers the row of buttons:
press F2 to hide it, or p for Purpose.

| Selection | Run |
|:--|:--|
| The whole pytest family | The whole suite |
| A file, or some tests | Those files and tests |
| T7 | T3 to T7: T7 needs T3 to T6 |
| One scenario | Its steps in the open session: Connect first |

| During and after a run | Behaviour |
|:--|:--|
| Start (pytest, T1-T8) | The TUI closes the port, the run opens it |
| Live | Counters, current test, one line per test, TX and RX in the monitor (5 updates per second); during T1–T8 the monitor shows TX/RX only, with one separator per test |
| Stop | SIGINT to the run; during a flash it waits for the flash end, a second Stop kills it at once |
| End of a pytest run | The TUI connects again |
| End of T1-T8, or a Stop forced during a flash | `UNKNOWN_IMAGE`; the TUI offers to flash hil-bench, then connects |
| Scenario prompt | Yes or No; a No fails the step, the next steps still run |
| Instruction to the operator | In bold on the progress line, after `>>>`, until its test ends |

Each run has its own folder `work/hil-results/<date-time>-<suite>/` with
`events.jsonl`, `run.json` and, for pytest, `junit.xml` and `pytest.log`.

### Options and operator tests

The Options button opens the options of the pytest runs, listed in
`tests/tui/config/run_options.yaml`. They stay until the TUI closes; the
line "Options" shows what the next pytest run gets, `none` when all have
their default value. T1–T8 and the scenarios get none.

| Option | Variable | Values |
|:--|:--|:--|
| Operator at the board | `HIL_OPERATOR` | Ticked: the operator tests run; they are skipped otherwise |
| Drawing colour | `HIL_DRAW_COLOR` | A colour of `colors.yaml`, or its French name or `0x…` typed in the field beside it; black by default |
| Target seed | `HIL_TOUCH_SEED` | The seed of an earlier run, to get the same targets; empty for new ones |

To play the touch operator tests (`cases/test_touch.py`):

| Step | Action |
|:-:|:--|
| 1 | Options: tick "Operator at the board", choose the colour, OK |
| 2 | Mark `test_touch_draw`, `test_touch_accuracy` or `test_touch_corner`, then Run |
| 3 | Wait for the flash, then follow the instruction after `>>>` on the progress line |
| 4 | Read the results in the list: one line per test, and one per instruction |

With the operator option, a run of the whole suite waits for the operator too:
clear it before leaving the board. A TUI started with a variable set, such as
`HIL_OPERATOR=1 python3 tests/tui/hil_tui.py`, opens with that option.

### Purpose of T1–T8

The Purpose button, next to Options, or the key p in the tree, shows what
the T test under the cursor proves. On the family "UART RX T1-T8" the window
lists the eight tests. Purpose is grey on the pytest and scenario nodes.

| Line | Content |
|:--|:--|
| Id and title | From `uart_rx.yaml`, as in the tree |
| Purpose | What the test proves |
| Checks | What it sends or does |
| Expected | What the board must answer |
| Runs after | The tests it needs first, for T7 only |

The texts come from `tests/tui/config/rx_purposes.yaml`, one entry per id of
`uart_rx.yaml`; a changed test needs its entry updated there. A test without
an entry shows "no description" in red, and an unreadable file shows its
error at the top of the window: the TUI goes on. Purpose also works during a
run; the display of the run waits while the window is open and catches up
when it closes.

### Monitor during T1–T8

The monitor has two views; its title names the one shown.

| View | Lines |
|:--|:--|
| all lines | Every line: flash output, session, TX, RX, warnings |
| TX/RX only | `→ TX` in cyan, `← RX` in green, `⇄ BAUD` in yellow for a baud rate change, and `── T3 Framing error ──` at the start of each test |

A T1–T8 run switches to TX/RX only; a pytest run or a scenario switches back
to all lines. The view stays after the run, and F8 or ctrl+s switches it at
any time. Both views keep receiving their lines, the last 5000 each, so a
switch loses nothing. T3 in TX/RX only:

```text
── T3 Framing error ──
13:00:03.123 ⇄ BAUD 9600
13:00:04.123 → TX   \x00
13:00:05.123 ← RX   [FE]
13:00:06.123 ⇄ BAUD 115200
13:00:07.123 → TX   RECOVERY_OK
13:00:08.123 ← RX   RECOVERY_OK
```

## Report

Export is grey until a run ends. It is then active whatever the verdict,
`INTERRUPTED` after a Stop included, and grey again during the next run. It
writes `report.md` and `report.html` in the folder of the last run; the
progress box shows the steps and the message line gives their path. The
message line keeps one line: a text too long for it ends with an ellipsis
(…). The report holds the verdict, the totals, one line per test with its
outcome (`tests/protocol.md` section 7.3), the banner, the Git commit, the
run options, the timeouts that differ from section 8.1 and, for each
failure, the last request and the records received for it.

After a run killed with the TUI, rebuild the report from `events.jsonl`:

```bash
python3 tests/tui/core/report.py work/hil-results/<date-time>-<suite>
```

The report is then `INTERRUPTED` and counts only the tests that ran. Open the
page from WSL with
`explorer.exe "$(wslpath -w work/hil-results/<date-time>-<suite>/report.html)"`.

### Save on Quit

Quit (ctrl+q or ctrl+l) after a run whose report was not exported asks
"Do you want to save the test report of this session?", Yes focused.

| Answer | Effect |
|:--|:--|
| Yes | Writes `report.md` and `report.html` as Export does, then quits; the terminal shows `Report written: work/hil-results/<date-time>-<suite>/report.md (+ report.html)` |
| No | Quits without the report; the run folder keeps its raw results |
| Escape | Closes the question and stays in the TUI; the next Quit asks again |

No question without a finished run, once the report of the last run is
exported, or after a run stopped by Quit. A failed export keeps the TUI open
with the error on the message line. A Quit during an export quits once the
report is written.

## Event stream (plugins/hil_events.py)

The TUI follows a pytest run through `events.jsonl`, written by a plugin that
is loaded only on request. Without it, pytest, `ci/scripts/hil.sh` and
Jenkins are unchanged. It can also be run by hand:

```bash
PYTHONPATH=tests/tui/plugins python3 -m pytest tests/host/hil -m smoke \
    -p hil_events --hil-events /tmp/ev.jsonl
tail -f /tmp/ev.jsonl    # In another terminal: the run, live
```

One JSON object per line, flushed at once: a run killed with SIGKILL keeps
every line written so far. Each line has `t` (epoch seconds) and `event`:

| `event` | Fields |
|:--|:--|
| `session_start` | `pid`, `args`, `rootdir` |
| `collected` | `count`, `nodeids` |
| `test_start` | `nodeid` |
| `log` | `nodeid` (null outside a test), `logger`, `level`, `text`: every `hil.*` record (TX, RX, `RUN cmake`, banner), the same lines as `pytest.log` |
| `report` | `nodeid`, `when` (setup, call, teardown), `outcome`, `hil_outcome`, `duration`, `message`, `xfail` |
| `test_end` | `nodeid` |
| `session_end` | `exitstatus` |

`hil_outcome` of a phase:

| Cause | `hil_outcome` |
|:--|:--|
| Phase passed | `PASS` |
| Skip or xfail | `SKIPPED` |
| `HilOutcome` exception | Its outcome, e.g. `UNEXPECTED_RESET` (`tests/protocol.md` section 7.3) |
| `assert` | `FUNCTIONAL_ERROR` |
| Any other exception | `BENCH_ERROR` |

The plugin does not count. To get the `junit.xml` totals, count the `report`
lines as pytest does: a passed `call` is passed, a failed `call` a failure, a
failed `setup` or `teardown` an error, a skip or an xfail skipped. The
`tests` attribute is their sum, less one for some teardown errors; the rule
changed in pytest 9.1 (pytest issue #3850):

| Failed `teardown` after | pytest < 9.1 | pytest ≥ 9.1 |
|:--|:--|:--|
| A failed `call` (two test cases in `junit.xml`) | Less one: counted once | Counted twice |
| Anything else (passed `call`, skip, failed `setup`) | Counted twice | Less one: counted once |

`core/runner.py` counts by the rule of the installed pytest, the one that runs
the tests. A write error never fails the tests: one line on stderr, then the
stream stops.
