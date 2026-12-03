<!-- SPDX-License-Identifier: MIT -->
<!--
****************************
\file       work/doc_zak/phaseM_cmake.md
\brief      Phase M: CMake replaces the Makefile.

\author     Z. BEN-AKKA
\version    1.2
\date       03/12/2026

\details
  Reference document of phase M. It records the target layout, the
  acceptance criteria, the design notes and decisions, the files to update,
  the working rules and the ordered sub-steps, so that the work can be
  resumed without any other context. Progress is tracked by issue #162, not
  in this file.

\section phaseM_cmake_md_version_history Version history
| Version | Date       | Author      | Description                                                  |
|:-------:|:----------:|:------------|:-------------------------------------------------------------|
| 1.0     | 02/12/2026 | Z. BEN-AKKA | Initial version.                                             |
| 1.1     | 03/12/2026 | Z. BEN-AKKA | Proofs C1–C6 and changes to the plan.                        |
| 1.2     | 03/12/2026 | Z. BEN-AKKA | C6 met: Jenkins check of PR #163, screen of 11-text-console. |
****************************
-->

# Phase M — CMake replaces the Makefile

## 1. Purpose

The images are built by GNU Make: the root `Makefile` declares the images,
and `stm32f7508-dk/board.mk` provides the toolchain, the memories and the
recipes. Phase M moves the build to CMake, with the "Unix Makefiles"
generator: one `CMakeLists.txt` per application and per firmware test
image, the board description in the submodule, one preset per board. The
bench (`programmer.py`, the TUI runner) and the CI scripts call `cmake`.
Every binary stays byte for byte the same.

Out of scope:

- `cd/release.mk` of phase F: adapted to CMake when phase F is resumed;
- the Python tests: they stay run by pytest, not by ctest;
- the documents of the past phases (`work/doc_zak/phase*.md`) and the user
  plans of `work/doc_zak/`: they keep their `make` commands.

## 2. Target layout

| File | Role |
|:--|:--|
| `CMakeLists.txt` (root) | `project`, `BOARD`, includes the board and `cmake/images.cmake`, `add_subdirectory` of the applications and test images, targets `documentation` and `format` |
| `CMakePresets.json` | Preset `stm32f7508-dk`: Unix Makefiles generator, build folder `work/build/stm32f7508-dk`, toolchain file |
| `cmake/images.cmake` | `add_image(<name> SOURCES … MODULES … MEMORY … CFLAGS …)` and `add_group(<app> <images…>)`, the `IMAGE` and `GROUP` templates of the Makefile |
| `cmake/hil_build_id.cmake` | Run by `cmake -P` at every build: rewrites `hil_build.h` only when the build ID changes |
| `dev/apps/NN-*/CMakeLists.txt` | 11 files. 07 also declares `07-lcd-logo-xip`; 08, 09, 10 and 11 declare their `-app` / `-boot` pair; 09 generates `app_hash.h` and has the `-tamper` target |
| `tests/firmware/hil_bench/CMakeLists.txt`, `tests/firmware/uart_diag/CMakeLists.txt` | The two test images |
| `stm32f7508-dk/toolchain.cmake` | `arm-none-eabi-*`, `CMAKE_SYSTEM_NAME Generic`, try-compile as a static library (no C library) |
| `stm32f7508-dk/board.cmake` | Replaces `board.mk` at the same place: board sources, CPU options, memories (`flash`, `qspi`: linker script, address, OpenOCD options, DFU), `board_*` functions (link, bin, flash, dfu, size, disasm, sections), targets `reset` and `reset-sw` |

The outputs stay in `work/build/stm32f7508-dk/<image>/<image>.{elf,bin,map}`:
`work/phaseM_ref.sha256` and `Programmer.build_id()` keep their paths. The
target names stay: `<image>`, `<image>-flash`, `-dfu`, `-size`, `-disasm`,
`-sections`, the groups, `all`, `reset`, `reset-sw`, `documentation`,
`format`, `09-securebootloader-tamper`. `help` becomes the CMake help;
`list` and `<image>-clean` go (`clean`, `--clean-first`).

```sh
cmake --preset stm32f7508-dk                                    # once: configure
cmake --build --preset stm32f7508-dk --target 01-blink-flash    # build and flash
cmake --build --preset stm32f7508-dk                            # every image
```

## 3. Acceptance criteria

The criteria are set on 02/12/2026. No criterion is added without an
explicit decision of the developer. The proofs will be in section 9. The
values come from step M0, at `develop` `640b53a`.

| # | Criterion | Proof |
|:-:|:--|:--|
| C1 | From an empty build folder, `cmake --build` gives no warning and the 18 images other than hil-bench keep their sha256; hil-bench builds | `sha256sum -c work/phaseM_ref.sha256` (18 OK) |
| C2 | Incremental builds: a second build compiles nothing; touching one `main.c` recompiles only it; changing 09-app regenerates `app_hash.h` then rebuilds 09-boot; `hil_build.h` keeps its format and `-dirty` is right | Build logs |
| C3 | The flash, dfu, reset, reset-sw and tamper commands of CMake are those of `make -n`: same OpenOCD options, addresses and `dfu.py` call; only the paths become absolute | Dry run (`-- -n`), nothing executed |
| C4 | No `Makefile` nor `board.mk` is left; no `make` command is left in the code and the maintained documents (outside the documents of section 1) | `git ls-files`, `git grep` |
| C5 | Unit tests 92 passed, collection 384, TUI suite 518 passed (27 deselected) | pytest |
| C6 | On the board, run by the developer: full HIL suite through pytest (hil-bench flashed through CMake), `ci/scripts/rx_check.sh` T1–T8, `11-text-console-flash` checked on the screen; then the Jenkins check of the pull request is green | Logs pasted by the developer, Jenkins |

## 4. Design notes and decisions

- The Makefile links `startup.c`, `board.c`, the sources of the image, then
  the modules. `add_executable` lists them in the same order, so the
  linker places the sections in the same order.
- The code uses no `__FILE__`, `__DATE__` nor `__TIME__`: the absolute
  source paths of CMake only change the debug information, which is not in
  the `.bin` files.
- `-MMD -MP` leave the project options: CMake tracks the headers itself.
- `hil_build.h`: `git rev-parse --short=7 HEAD`, plus `-dirty` when
  `git diff --quiet HEAD --` fails, `unknown` outside a git checkout
  (protocol.md section 4.1). The script runs at every build and rewrites
  the header only when its content changes, so an unchanged tree rebuilds
  nothing.
- `app_hash.h` of 09: a custom command on the 09-app binary and
  `fwhash.py`, a dependency of the 09-boot objects.
- Decisions of the developer, 02/12/2026:
  1. the board is chosen by a CMake preset (`--preset stm32f7508-dk`),
     not by `BOARD=`;
  2. `programmer.py` runs `cmake --preset` when the build folder has no
     `CMakeCache.txt`, so that the TUI works on a fresh checkout;
  3. the keys of `bench.yaml` stay (`timeouts.make`, `firmware_target`...):
     only its comments change; the fixtures, `qspi_dump.py`, `session.py`
     and the format shared with hil-host are not touched;
  4. `board.cmake` and `toolchain.cmake` sit at the root of the submodule,
     in place of `board.mk`;
  5. `work/build/stm32f7508-dk` is removed before the proof of C1, after a
     new agreement of the developer.
- The Makefile stays until step M13, so that C1 to C3 compare both builds
  on the same tree. Every commit builds with at least one of them.
- CMake 3.22.1 is installed (presets version 3). The CMake version of the
  Jenkins agent is NOT VERIFIED; the first check of the pull request shows
  it.

## 5. Files to update

Measured at `640b53a` with `git grep` on `make`, `Makefile` and `board.mk`,
outside the documents of section 1. The exact list of step M16 is measured
again at that step.

| File | Reference |
|:--|:--|
| `tests/host/hil/adapters/programmer.py` | `make --no-print-directory -C <repo> <target>`, `RUN make` log |
| `tests/host/tui/core/runner.py` | `rx_check` commands, `RUN make` events |
| `tests/host/tui/tests/test_runner.py` | `RUN make` texts |
| `ci/scripts/build.sh` | `make clean`, `make all` |
| `ci/scripts/rx_check.sh` | `make uart-diag-flash`, `make reset` |
| `tests/host/config/bench.yaml` | Comments on the make targets |
| `tests/firmware/hil_bench/inc/hil_protocol.h` | Comment "generated by the Makefile" |
| `tests/host/tui/ui/app.py` | Messages `make hil-bench-flash` |
| `ci/README.md`, `tests/host/hil/run_tests.md`, `tests/host/rx_check/run_tests.md`, `tests/host/tui/README.md`, `tests/host/tui/hil_tui.md`, `dev/apps/10-touch-paint/README.md`, `dev/apps/11-text-console/README.md` | Commands and text |
| Docstrings and comments: `hil_events.py`, `monitor.py`, `qspi_dump.py`, `uart_rx_check.py`, `test_smoke.py`, `test_protocol_startup.py` and others | `make reset`, `make hil-bench-flash` |
| `stm32f7508-dk/README.md`, `board/docs/mainpage.md`, `board/scripts/Doxyfile`, `board/scripts/format_cxx.sh` | Commands and comments naming the Makefile |
| `Makefile`, `stm32f7508-dk/board.mk` | Removed |

## 6. Working rules

- Issue: #162. No phase branch: the sub-branches `phaseM-cmake/<task>`
  follow each other, the first one created from `develop` `640b53a`; one
  pull request from the last one into `develop` at the end.
- One file per sub-branch, with `\version` +1, `\date` and an English
  history line. A new file starts at 1.0.
- Each step gets its own plan, validated by the developer before it starts;
  a commit is made only after the developer's agreement on the checks.
- Commits `<type>[file] : description`, no co-author line.
- Submodule: branch from its `main`, merge `--no-ff` into its `main`, push,
  delete the branch; then the pointer is committed in the main repository
  on a sub-branch.
- No direct push to `main`, `develop` nor `phase*/integration`. The
  developer merges on GitHub. During a Jenkins check, the TUI and miniterm
  are closed and the touch panel is not touched.
- The developer does every board manipulation (flash, reset, pytest on the
  board, miniterm).
- `make documentation` (and later its CMake target) is never run by the
  assistant: it wipes `work/doc`.

## 7. Steps

| # | Where | Content | Commits |
|:--|:--|:--|:--|
| M0 | Main | Issue #162; `work/phaseM_ref.sha256` copied from `phaseL_ref.sha256`; `make clean all`: 0 warning, 18 OK; unit 92, collection 384, TUI 518. Done 02/12/2026, no commit | — |
| M1 | Main | This document 1.0 | `935c7c6` |
| M2 | Submodule, round 1 | `toolchain.cmake`, `board.cmake` (new), one branch each, merged into its `main` and pushed | submodule `c0fd1cc`, `f9e2d5e` (`main` `89a0bba`) |
| M3 | Main | Submodule pointer (`board.mk` still present) | `0b9f685` |
| M4 | Main | `cmake/images.cmake` (new) | `c9db7ec` |
| M5 | Main | `cmake/hil_build_id.cmake` (new) | `9a184ba` |
| M6 | Main | `dev/apps/*/CMakeLists.txt`, 11 sub-branches | `3d3ede3` .. `ec21b60` |
| M7 | Main | `tests/firmware/hil_bench/CMakeLists.txt`, `tests/firmware/uart_diag/CMakeLists.txt` | `2aa22f9`, `cb9aa74` |
| M8 | Main | `CMakePresets.json` | `abe479c` |
| M9 | Main | `CMakeLists.txt` (root); proofs C1, C2 and C3 with the Makefile still present | `677fd64` |
| M10 | Main | `programmer.py` 1.3: `cmake --build`, configuration when needed, `RUN cmake <target>` | `0da479d` |
| M11 | Main | `runner.py`, then `test_runner.py` | `4796d9c`, `54a4152` |
| M12 | Main | `ci/scripts/build.sh` 1.3, `ci/scripts/rx_check.sh` 1.1 | `fb281db`, `4653753` |
| M13 | Main | `git rm Makefile` | `65cfda4` |
| M14 | Submodule, round 2 | `git rm board.mk`; `README.md`, `mainpage.md`, `Doxyfile` and `format_cxx.sh` comments; merged into its `main` and pushed | submodule `e696a83`, `a68a33e`, `a7bb58c`, `6bf1af8`, `fac14f9` (`main` `1ea4b41`) |
| M15 | Main | Submodule pointer | `95cd969` |
| M16 | Main | Documents, messages and comments of section 5, one sub-branch per file | 26 commits, `fe533b6` .. `ce2b0e2` |
| M17 | Main | This document 1.1 with the proofs; one pull request into `develop` | this commit |

## 8. Phase F (for the record)

`cd/release.mk` of phase F (worktree `-phaseF`) calls make targets. It is
adapted to CMake when phase F is resumed, not in phase M.

## 9. Proofs

| # | Result | How |
|:-:|:--|:--|
| C1 | Met: 0 warning, 18 OK; hil-bench builds | Empty build folder at M9 (decision 5), then `sha256sum -c work/phaseM_ref.sha256` after M9, M13, M14, M15, M16 and on the final tree of M17 |
| C2 | Met | On the final tree (`ce2b0e2`): a second build compiles nothing; touching `dev/apps/01-blink/main.c` recompiles that file in its three images (01-blink, 08-app, 09-app, which share it) and nothing else; 09-app changing regenerates `app_hash.h` then rebuilds 09-boot; `hil_build.h` holds `ce2b0e2` on a clean tree and `ce2b0e2-dirty` with a tracked file modified |
| C3 | Met: 46 of 46 targets | At M9, the commands of the flash, dfu, reset, reset-sw and tamper targets (CMake dry run) compared with `make -n` by a script; only the paths become absolute |
| C4 | Met | `Makefile` (M13) and `board.mk` (M14) removed; `git grep` on `make`, `Makefile` and `board.mk` only finds the mentions listed below |
| C5 | Met: unit 92 passed, collection 384, TUI **519** passed (27 deselected) | pytest at M16; 519 and not 518: M11 added `test_rx_steps` |
| C6 | Met; see below | Board runs of the developer, Jenkins check of PR #163 |

Mentions of `make` kept on purpose (C4): the "Unix Makefiles" generator
name; the `timeouts.make` key of `bench.yaml` and the code that reads it
(decision 3); the version history lines; the English verb "make"; the
recorded data of `test_ui_traffic.py`; the documents of section 1; the
comment of `runner.py` on the process group, since the generator runs
`make` under `cmake --build`.

C6, board runs of the developer:

| Run | Result |
|:--|:--|
| `pytest -m smoke` (hil-bench flashed through CMake), at M10 | 4 passed; `RUN cmake hil-bench-flash` and `RUN cmake reset` in the log |
| TUI, run T1, at M11 | Passed |
| `ci/scripts/rx_check.sh` T1–T8, at M12 | Passed |
| Full HIL suite through pytest | Passed: run by the `pr-merge` Jenkins check of PR #163 (Build, UART T1–T8, HIL) |
| `11-text-console-flash`, checked on the screen | Passed: checked by the developer on 03/12/2026, after the merge |
| Jenkins check of the pull request | `continuous-integration/jenkins/pr-merge` and `continuous-integration/jenkins/branch`: pass. CMake version of the agent: NOT VERIFIED (the Jenkins console needs a login) |

Other checks at M16: `format_cxx.sh --check` on 46 files; Doxygen run
through a scratch Doxyfile (`@INCLUDE`, never the `documentation` target)
gives the same two warnings as before phase M (`\ref` to the documents of
phases G and I in the READMEs of 10 and 11).

## 10. Changes to the plan

- M7: `REPO` of the hil-bench build ID is `${CMAKE_CURRENT_SOURCE_DIR}`,
  not `${CMAKE_SOURCE_DIR}`: the scratch test built the folder on its own,
  where `CMAKE_SOURCE_DIR` is not the repository root.
- M9: once, a second build redid 2 steps. It was not reproduced; the cause
  is NOT VERIFIED. C2 measured again on the final tree is met.
- M10: `programmer.py` was committed before the developer's agreement; the
  developer kept the commit.
- M11: the cross-check (old tests against the new `runner.py`) was
  announced with 4 failures; 1 was measured.
- M14: the submodule README was rewritten; its "Start a new project" and
  "Board API" sections were removed at the developer's request.
- M16: 26 files, measured again with `git grep`; section 5 was only
  indicative.
- 11-text-console-boot relinked without compiling once at M17, on the first
  build after the M16 commits; the cause is NOT VERIFIED and its sha256 is
  unchanged.
- Left for later: the structure of the Doxygen pages (two "README" entries,
  the Python namespaces, a `_Static_assert` page), done in phase N
  (`work/doc_zak/phaseN_doxygen.md`); `cd/release.mk` with phase F
  (section 8).
