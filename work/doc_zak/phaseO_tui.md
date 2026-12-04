<!-- SPDX-License-Identifier: MIT -->
<!--
****************************
\file       work/doc_zak/phaseO_tui.md
\brief      Phase O: the HIL bench TUI moves to tests/tui.

\author     Z. BEN-AKKA
\version    1.0
\date       04/12/2026
\details
  Reference document of phase O. It records the goal, the decisions, the
  ordered sub-steps and the test results, so that the work can be resumed
  without any other context. Progress is tracked by issue #167, not in this
  file.

\section phaseO_tui_md_version_history Version history
| Version | Date       | Author      | Description                                       |
|:-------:|:----------:|:------------|:--------------------------------------------------|
| 1.0     | 04/12/2026 | Z. BEN-AKKA | Initial version.                                  |
****************************
-->

# Phase O — The HIL bench TUI moves to tests/tui

## 1. Purpose

The TUI of the HIL bench lives in `tests/host/tui`, under the host side of
the pytest suite. Phase O (issue #167) moves it to `tests/tui`. The files
that only the TUI uses move with it to `tests/tui/config`:
`commands.yaml`, `run_options.yaml` and `rx_purposes.yaml`. `bench.yaml` and
`colors.yaml` stay in `tests/host/config`: the pytest suite shares them.

## 2. Decisions

- **Location**: `tests/tui`.
- **Repository paths in one place**: `core/paths.py`. The repository root is
  found by `CMakePresets.json`. `TUI_CONFIG` is the only line that changes
  with the move.
- **Import path of the HIL folder**: `tests/conftest.py` puts it on
  `sys.path`, instead of `pythonpath ../hil` in `pyproject.toml`.
- **`values_from.file` of `run_options.yaml`** (variant B): a bare name is
  read in the same folder; a path with `/` starts at the repository root.
  `..` and absolute paths are refused.
- **The move is one commit** (`git mv` and the `TUI_CONFIG` line): the only
  exception to one file per commit.
- **History kept**: the phase E step table of the TUI README keeps its old
  paths. The past phase reports in `work/doc_zak` are not changed.

## 3. Steps

| Step | File | Commit |
|:--|:--|:--|
| O1 | `core/paths.py` | `59ac257` |
| O2 | `tests/test_paths.py` | `2cac17f` |
| O2a | `tests/conftest.py` | `5fd7805` |
| O2b | `pyproject.toml` | `bb152cb` |
| O3 | `core/catalog.py` | `91484c8` |
| O4 | `core/purposes.py` | `b5821d7` |
| O5 | `core/run_options.py` | `789ccae` |
| O6 | `core/runner.py` | `59bd49d` |
| O7 | `core/suites.py` | `ca2adcc` |
| O8 | `core/session.py` | `9e1d547` |
| O9 | `tests/test_session.py` | `29cc246` |
| O10 | `tests/test_run_options.py` | `5c48e58` |
| O11 | `run_options.yaml` (colours by root path) | `3e97b2a` |
| O12 | The move: `git mv` and `paths.py` `TUI_CONFIG` | `fb2a5a5` |
| O13 | `ci/scripts/build.sh` | `0539892` |
| O14 | `ci/Jenkinsfile` skip regex | `c83418c` |
| O15 | `commands.yaml` header | `ff44e0f` |
| O16 | `rx_purposes.yaml` header | `66d9a55` |
| O17 | `run_options.yaml` header | `ee70304` |
| O17a | `tests/host/config/colors.yaml` header | `80f83b6` |
| O18 | `pyproject.toml` | `7160309` |
| O19 | `scenarios/lcd_colors.yaml` | `3a10492` |
| O20 | `scenarios/touch_check.yaml` | `dfc75a6` |
| O21 | `plugins/hil_events.py` | `ba60c13` |
| O22 | `core/report.py` | `b23525f` |
| O23 | `hil_tui.py` | `ce6c502` |
| O24 | `tests/test_catalog_board.py` | `1b2def8` |
| O24a | `tests/test_catalog.py` | `41c54f0` |
| O25 | `README.md` | `6662fff` |
| O26 | `hil_tui.md` | `959853b` |
| O27 | `ci/README.md` | `61fd821` |
| O28 | This report | this commit |

## 4. Tests

| Point | TUI suite |
|:--|:--|
| Before phase O | 519 passed, 27 deselected |
| After O2 (`test_paths`, 13 tests) | 532 passed |
| After O10 (5 new tests) | 537 passed, 27 deselected |
| O11 to O24a (every gate) | 537 passed, 27 deselected |

- Every `*.py` and `*.yaml` step was checked by the `test-runner` subagent in
  `gate` mode (full TUI suite, files unchanged during the run) before
  staging.
- The 27 `@board` tests are collected by
  `python3 -m pytest tests/tui -m board --collect-only` after the move
  (24 in `test_catalog_board.py`, 1 in `test_display_latency.py`, 1 in
  `test_responsiveness.py`), checked at O24.
- One timing flake, twice: `test_gap_over_a_fake_full_suite` failed in the
  first O5 run (641 ms) and in the first O15 run (599 ms), for a limit of
  500 ms, both under WSL2 load. Each time the test passed alone and a second
  full run was clean.
- The `.sh`, Jenkinsfile and `.md` steps (O13, O14, O25 to O27) need no TUI
  run. O13 and O14 were checked with `bash -n` or a check script, and O12 with
  a check script that the move is complete and `core/paths.py` points to
  `tests/tui`.
- Final check: `git grep host/tui` finds only the past phase reports in
  `work/doc_zak`, `plan_test_hil.md` and the phase E step table of
  `tests/tui/README.md`, kept as history with a note.
- No HIL pytest and no board action during the phase. The Jenkins check of
  the phase pull request is the board proof (pending).

## 5. After the phase

- One pull request into `develop`.
- Update `CLAUDE.md` and the memory with the new paths.
