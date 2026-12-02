<!-- SPDX-License-Identifier: MIT -->
<!--
****************************
\file       work/doc_zak/phaseK_uart_view.md
\brief      Phase K: readability of the UART RX tests T1 to T8 in the TUI.

\author     Z. BEN-AKKA
\version    1.1
\date       02/12/2026

\details
  Reference document of phase K. It records the acceptance criteria, the
  design choices, the values with their sources, the working rules and the
  ordered sub-steps, so that the work can be resumed without any other
  context. Progress is tracked by the GitHub issue of section 6, not in this
  file.

\section phaseK_uart_view_md_version_history Version history
| Version | Date       | Author      | Description      |
|:-------:|:----------:|:------------|:-----------------|
| 1.0     | 01/12/2026 | Z. BEN-AKKA | Initial version. |
| 1.1     | 02/12/2026 | Z. BEN-AKKA | Add the proofs, the steps as done and the changes to the plan. |
****************************
-->

# Phase K — Readability of T1 to T8 in the TUI

## 1. Purpose

In the TUI, the UART RX tests T1 to T8 show only an id and a title
("T5 Hardware overrun"): the user cannot see what a test checks or what it
expects. During a run, their TX and RX lines reach the monitor mixed with
the flash output and the information lines, with nothing to tell which test
they belong to.

Phase K changes the presentation only:

- a **Purpose** button, and the key `p`, show the objective, the checks and
  the expected result of the test under the cursor;
- the monitor gets a **TX/RX only** view, on by default during a T1 to T8
  run, where TX and RX are told apart at a glance.

Out of scope, unchanged: `tests/host/rx_check/uart_rx_check.py`,
`tests/host/rx_check/plans/uart_rx.yaml`, `tests/host/tui/core/runner.py`,
`tests/host/tui/core/suites.py`, the uart-diag firmware and every UART
sequence. The tests and their validation logic do not change.

## 2. Acceptance criteria

The criteria are set on 01/12/2026. No criterion is added without an
explicit decision of the developer. The proofs will be in section 10.

| # | Criterion | Proof |
|:-:|:--|:--|
| C1 | Each of T1 to T8 has a description (objective, checks, expected result), shown by the Purpose button or the key `p`; on the family node the window lists the 8 | `test_ui_purpose.py`, then checked by eye |
| C2 | The texts live in `rx_purposes.yaml`, never in the code; its ids and those of `uart_rx.yaml` match both ways; a missing description is shown, without a crash | `test_purposes.py`, `test_extensibility.py` |
| C3 | During a T1 to T8 run the monitor shows only TX, RX, the baud rate changes and one separator per test; TX and RX differ by an arrow and a colour | `test_ui_traffic.py`, run on the board |
| C4 | F8 switches between the two views without losing a line; pytest runs and scenarios keep the full view | `test_ui_traffic.py` |
| C5 | The Purpose button can be used at 80 columns | Interface test at 80 × 24 |
| C6 | The tests are untouched: `git diff` empty on the out-of-scope files, the 18 images unchanged; on the board T1 to T8 give 8/8 PASS in the TUI and `ALL PASSED: 8/8` with `uart_rx_check.py` | diff, sha256, board runs |
| C7 | No regression: TUI suite green (display delay included), 92 `unit` tests, Jenkins check green | Suites, pull request |

## 3. Constraints

| Constraint | Consequence |
|:--|:--|
| The TUI fits 80 columns; the four buttons of the Tests tab fill their line (`tests_pane.py`) | The fifth button is measured at 80 × 24; if it does not fit, the buttons take the width of their label (`min-width` 10 to 6) |
| The TUI code names no command and no test (`test_extensibility.py`) | The descriptions are data, in `tests/host/config/rx_purposes.yaml` |
| The monitor keeps 5000 lines at most | A full T1 to T8 run fits; the view switch redraws from the lines kept, so nothing is lost |
| The display delay of the monitor is measured (`test_display_latency.py`, phase E C3) | The filter adds no wait; the delay test must stay green |
| Text is written as Rich `Text`, never as markup | Received bytes such as `[FE]` keep showing as they are |
| Textual 8.2.8, pinned | No new dependency |
| `make documentation` removes `work/doc` | Not run in this phase |
| The board and its port serve Jenkins and the developer in turn | During a build, TUI and miniterm closed |

## 4. Architecture

```text
tests/host/config/rx_purposes.yaml   Purpose, checks and expected result of each T id (new)
tests/host/tui/core/purposes.py      Load and check rx_purposes.yaml, without Textual (new)
tests/host/tui/ui/purpose_screen.py  Purpose window, modal like the Options window (new)
tests/host/tui/ui/tests_pane.py      Purpose button next to Options, key p, message TestsPane.Purpose
tests/host/tui/ui/monitor.py         Full and TX/RX only views, arrows and colours, separators, redraw
tests/host/tui/ui/app.py             Purpose wired, TX/RX view during T1 to T8, key F8, one separator per test
tests/host/tui/tests/                test_purposes.py, test_ui_purpose.py, test_ui_traffic.py (new)
tests/host/tui/hil_tui.md            User guide
tests/host/tui/README.md             Reference of the TUI
```

`rx_purposes.yaml`, one entry per id of `uart_rx.yaml`:

```yaml
schema_version: 1
tests:
  T3:
    purpose: A byte with a bad stop bit is reported and does not block reception
    checks: 1 byte at 9600 baud, then a valid line at 115200
    expected: "[FE], then the exact echo of RECOVERY_OK"
```

| Item | Choice | Reason |
|:--|:--|:--|
| Purpose window | Id and title, then Purpose, Checks and Expected; "Runs after T3 T4 T5 T6" for a test with `after`; Escape or Close | The title and `after` already come from the discovery (`core/suites.py`) |
| Button and key | Next to Options; key `p` on the tree; enabled on a T item or on the T1 to T8 family, the family listing the 8 | One button for the test under the cursor: the tree has no button per row |
| Missing text | The window shows "no description in rx_purposes.yaml" in red | A data error must not stop the TUI |
| TX/RX only view | `→ TX` cyan, `← RX` green, `⇄ BAUD` yellow, a separator `── T3 Framing error ──` at each test start | Direction readable at a glance; the baud changes explain T3 and T4 |
| Switch | Automatic at the start of a T1 to T8 run; F8 or `^S` toggles; the monitor title names the view | The flash output stays one key away; `^U` deletes the text left of the cursor in a Textual `Input` |
| Two logs | The monitor holds one RichLog per view, both fed live; the hidden one has a height of 0 | Rewriting 5000 lines on a switch took 1.1 to 1.6 s; showing the other log takes 2 to 3 ms |
| Files of a run | `pytest.log`, `events.jsonl` and the report unchanged | Presentation only |

## 5. Sources

| Value | Source |
|:--|:--|
| Ids, titles, parameters and expected results of T1 to T8 (the numbers quoted in the descriptions) | `tests/host/rx_check/plans/uart_rx.yaml` 1.6 |
| T7 runs after T3 to T6 | `uart_rx.yaml` 1.6, `after: [T3, T4, T5, T6]` |
| Trace lines of a T1 to T8 run: `TX  `, `RX  `, `BAUD ` | `uart_rx_check.py` `TracedLink`; `core/runner.py` `_RX_TRACE` |
| A `BAUD 9600` line reaches the monitor as an INFO line `serial: BAUD 9600` | `core/runner.py` (logger `hil.serial`, level INFO); `ui/app.py` `_run_line()` |
| TX and RX prefixes, current colours (TX bold cyan, RX bold green) | `ui/monitor.py` `DIRECTIONS`, `STYLES` |
| Four buttons fill 80 columns | `ui/tests_pane.py`, CSS of `#actions` |

Not verified on 01/12/2026, verified since:

| Item | Result |
|:--|:--|
| The fifth button at 80 columns | Measured at K6 and kept by `test_ui_purpose.py`: Refresh ends at column 77, `#actions` at 78, with `min-width` 6 |
| The characters `→ ← ⇄ ─` in the terminal | Shown correctly on the board run of 01/12/2026, checked by eye by the developer; no ASCII fallback needed |

## 6. Issues and labels

| Issue | Content |
|:--|:--|
| #155, `enhancement` | Phase K, C1 to C7 |

Each pull request carries its label and `Refs #155`. The issue is closed by
hand with a comment.

## 7. Working rules

The rules of `ci/README.md` section 9 apply, with these additions:

- One file per sub-branch `phaseK-uart-view/<task>`, stacked, one commit
  each. **One pull request for the whole phase**, after K13, into
  `phaseK-uart-view/integration`; the developer merges.
- The plan of each sub-step is validated before its sub-branch exists. The
  result is shown before the commit.
- The developer runs every check on the board. A check counts as passed once
  its output has been pasted or its run folder has been read.
- At the end, `git diff phaseK-uart-view/integration` is empty on the
  out-of-scope files of section 1.
- Reference of C6: `work/phaseK_ref.sha256` (outside git), the 18 images
  other than `hil-bench` at `02329eb`. Check: `make clean`, `make all`, then
  `sha256sum -c --quiet work/phaseK_ref.sha256`.
- Totals are measured before they are announced.

## 8. Release

No tag in this phase. Phase J (`fw=2.0.0 proto=2.0`) is in `develop` but not
tagged yet; a release (`v0.8.0` if free) is made at the developer's request.

## 9. Sub-steps

One file per sub-step, in this order, as done. Every commit was checked before
it was made; each sub-branch `phaseK-uart-view/<task>` starts from the one
before.

| # | File | Content | Criteria | Commit |
|:-:|:--|:--|:--|:--|
| K0 | — | Integration branch at `02329eb`, issue #155, sha256 reference | C6 | — |
| K1 | `work/doc_zak/phaseK_uart_view.md` 1.0 | This document | — | `9609e2c` |
| K2 | `tests/host/config/rx_purposes.yaml` 1.0 | The 8 descriptions | C1, C2 | `bc6cbca` |
| K3 | `tests/host/tui/core/purposes.py` 1.0 | Load and check, without Textual | C2 | `bc79971` |
| K4 | `tests/host/tui/tests/test_purposes.py` 1.0 | Valid file, ids against `uart_rx.yaml`, errors | C2 | `3e875b8` |
| K5 | `tests/host/tui/ui/purpose_screen.py` 1.0 | Purpose window | C1 | `1492438` |
| K6 | `tests/host/tui/ui/tests_pane.py` 1.2 | Purpose button, key `p` | C1, C5 | `774ee17` |
| K7 | `tests/host/tui/ui/monitor.py` 1.1 | Two views (one log each), arrows and colours, separators, BAUD lines | C3, C4 | `010de30` |
| K8 | `tests/host/tui/ui/app.py` 1.9 | Purpose wired, TX/RX view during T1 to T8, F8 or `^S`, separators | C1, C3, C4 | `6597de6` |
| K5b | `tests/host/tui/ui/purpose_screen.py` 1.1 | Close stays on screen at 80×24 | C5 | `5fe72c0` |
| K9 | `tests/host/tui/tests/test_ui_purpose.py` 1.0 | Button, key, texts, family, disabled cases, 80 columns | C1, C5 | `c1313bf` |
| K10 | `tests/host/tui/tests/test_ui_traffic.py` 1.0 | Fake T1 to T8 run: only TX, RX, BAUD and separators; F8; no line lost | C3, C4 | `a773135` |
| K11 | `tests/host/tui/hil_tui.md` 1.9 | User guide: Purpose, TX/RX view, F8 | — | `05758f9` |
| K12 | `tests/host/tui/README.md` 1.6 | Reference: new data file, two monitor views | — | `3ce1a6f` |
| K13 | `work/doc_zak/phaseK_uart_view.md` 1.1 | Proofs | C6, C7 | this commit |

### 9.1 Changes to the plan

Each change was approved by the developer before it was made.

| Step | Planned | Done | Reason |
|:-:|:--|:--|:--|
| K7 | One RichLog redrawn from a deque of the kept lines | One RichLog per view, both fed live, the hidden one at height 0 | The redraw of 5000 lines took 1.1 to 1.6 s and froze the TUI; the Rich rendering of each line costs about 0.15 ms. A switch now takes 2 to 3 ms |
| K8 | F8 or `^U` | F8 or `^S` | `^U` deletes the text left of the cursor in a Textual `Input`: it would not reach the application from a field |
| K5b | — (not planned) | `#entries` limited to 70% of the height | K9 found the Close button of the family window off screen at 80×24 and 80×30 |

Two limits were found that predate phase K; it does not change them (they
live in files out of its scope or in layout it does not touch). Both are
written in `tests/host/tui/hil_tui.md`:

| Limit | Seen | Work-around |
|:--|:--|:--|
| At 80×24 with the monitor shown, the monitor covers the row of buttons of the Tests tab, Run included | Measured on a copy of `phaseK-uart-view/integration`: the same at `02329eb` | F2 hides the monitor; the key `p` opens Purpose |
| `hil_tui.py --port` changes the port of the TUI session only: `core/runner.py` passes no port, so `uart_rx_check.py` and pytest open the port of `bench.yaml` | During the board check of 01/12/2026, the board came up as `/dev/ttyACM1` | Bring the board back to `/dev/ttyACM0`, or change `bench.yaml` locally without committing it |

## 10. Proofs

Measured on 01 and 02/12/2026 on `phaseK-uart-view/proofs`, before its
commit. The board runs were made by the developer.

| # | Proof | Result |
|:-:|:--|:--|
| C1 | `test_ui_purpose.py`, 21 tests, 8 mutants killed (button, key, kinds, markup, held events, one window, list height); window seen on the board by the developer (family and T3) | Met |
| C2 | `test_purposes.py`, 21 tests: ids of `rx_purposes.yaml` and `uart_rx.yaml` equal in both directions and in order, 14 refused files, no T id in the TUI code; 5 mutants killed. A bad file is shown in the window (`test_ui_purpose.py`) | Met |
| C3 | `test_ui_traffic.py`, 32 tests, 8 mutants killed. Board run `work/hil-results/20261201-200848-uart-rx`: T1 to T8 8/8 PASS, 113 TX, 114 RX and 4 BAUD lines; TX/RX only view, separators and arrows seen by the developer | Met |
| C4 | `test_ui_traffic.py`: F8 and `^S` switch without losing a line (from a field too), a pytest run and a scenario bring the full view back, the view stays after the run; F8 and `^S` used on the board | Met |
| C5 | Five buttons inside `#actions` at 80 columns (`test_ui_purpose.py`); `p` opens the window at 80×24; Close on screen at 80×24 (K5b). The click at 80×24 is limited by the monitor, as before phase K (section 9.1) | Met |
| C6 | `git diff phaseK-uart-view/integration` empty on `uart_rx_check.py`, `uart_rx.yaml`, `core/runner.py`, `core/suites.py`, `tests/firmware`, `dev`, the board submodule and the `Makefile`. `make clean`, `make all` (no warning), `sha256sum -c --quiet work/phaseK_ref.sha256`: 18 images unchanged. TUI 8/8 PASS (above); `uart_rx_check.py` after `make uart-diag-flash`: `ALL PASSED: 8/8` | Met |
| C7 | TUI suite `518 passed, 27 deselected` (444 at `02329eb`: + 21 `test_purposes.py`, + 21 `test_ui_purpose.py`, + 32 `test_ui_traffic.py`), `test_display_latency.py` included; `tests/host/hil -m unit`: `92 passed`; Jenkins: the check of the pull request | Met once the check is green |
