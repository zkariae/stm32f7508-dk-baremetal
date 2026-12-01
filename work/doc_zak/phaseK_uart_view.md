<!-- SPDX-License-Identifier: MIT -->
<!--
****************************
\file       work/doc_zak/phaseK_uart_view.md
\brief      Phase K: readability of the UART RX tests T1 to T8 in the TUI.

\author     Z. BEN-AKKA
\version    1.0
\date       01/12/2026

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
| Switch | Automatic at the start of a T1 to T8 run; F8 or `^U` toggles; the monitor title names the view | The flash output stays one key away |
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

NOT VERIFIED on 01/12/2026:

| Item | Checked at |
|:--|:--|
| The fifth button at 80 columns | K9 |
| The characters `→ ← ⇄ ─` in the WSL terminal and in VS Code; ASCII `->` and `<-` if they do not show | K8, by eye |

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

One file per sub-step, in this order. Every commit is checked.

| # | File | Content | Criteria |
|:-:|:--|:--|:--|
| K0 | — | Integration branch at `02329eb`, issue #155, sha256 reference | C6 |
| K1 | `work/doc_zak/phaseK_uart_view.md` 1.0 | This document | — |
| K2 | `tests/host/config/rx_purposes.yaml` 1.0 | The 8 descriptions | C1, C2 |
| K3 | `tests/host/tui/core/purposes.py` 1.0 | Load and check, without Textual | C2 |
| K4 | `tests/host/tui/tests/test_purposes.py` 1.0 | Valid file, ids against `uart_rx.yaml`, errors | C2 |
| K5 | `tests/host/tui/ui/purpose_screen.py` 1.0 | Purpose window | C1 |
| K6 | `tests/host/tui/ui/tests_pane.py` 1.2 | Purpose button, key `p` | C1, C5 |
| K7 | `tests/host/tui/ui/monitor.py` 1.1 | Two views, arrows and colours, separators, BAUD lines, redraw | C3, C4 |
| K8 | `tests/host/tui/ui/app.py` | Purpose wired, TX/RX view during T1 to T8, F8, separators | C1, C3, C4 |
| K9 | `tests/host/tui/tests/test_ui_purpose.py` 1.0 | Button, key, texts, family, disabled cases, 80 columns | C1, C5 |
| K10 | `tests/host/tui/tests/test_ui_traffic.py` 1.0 | Fake T1 to T8 run: only TX, RX, BAUD and separators; F8; no line lost | C3, C4 |
| K11 | `tests/host/tui/hil_tui.md` | User guide: Purpose, TX/RX view, F8 | — |
| K12 | `tests/host/tui/README.md` | Reference: new data file, two monitor views | — |
| K13 | `work/doc_zak/phaseK_uart_view.md` 1.1 | Proofs | C6, C7 |

## 10. Proofs

To be filled at K13.
