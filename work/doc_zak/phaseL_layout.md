<!-- SPDX-License-Identifier: MIT -->
<!--
****************************
\file       work/doc_zak/phaseL_layout.md
\brief      Phase L: the generic drivers, docs, scripts and tools move into the board submodule.

\author     Z. BEN-AKKA
\version    1.1
\date       02/12/2026

\details
  Reference document of phase L. It records the target layout, the
  acceptance criteria, the design notes, the files to update, the working
  rules and the ordered sub-steps, so that the work can be resumed without
  any other context. Progress is tracked by the GitHub issue of section 6,
  not in this file.

\section phaseL_layout_md_version_history Version history
| Version | Date       | Author      | Description      |
|:-------:|:----------:|:------------|:-----------------|
| 1.0     | 02/12/2026 | Z. BEN-AKKA | Initial version. |
| 1.1     | 02/12/2026 | Z. BEN-AKKA | Add the proofs, the steps as done and the changes to the plan. |
****************************
-->

# Phase L — Drivers, docs, scripts and tools into the board submodule

## 1. Purpose

The `stm32f7508-dk` submodule describes the board (`mcu.h`, `board.h/.c`,
`startup.c`, `linker/`, `board.mk`), but the generic drivers it is meant to
be used with, the documentation, the scripts and the host tools live in
`dev/` of the main repository. The submodule cannot be used on its own.

Phase L moves them into a new `board/` folder of the submodule. The main
repository keeps the applications (`dev/apps`) and the tests (`tests/`).
The Makefile stays: only its paths change, and every binary stays byte for
byte the same.

Out of scope:

- CMake: phase M replaces the Makefile, in its own issue, after phase L;
- `cd/release.mk` of phase F: adapted when phase F is resumed;
- the documents of the past phases (`work/doc_zak/phase*.md`) and the
  user plans of `work/doc_zak/`: they keep their historical paths;
- the existing files of the submodule keep their place.

## 2. Target layout

Before, at `develop` `e1a7086`:

```text
.
├── Makefile
├── dev/
│   ├── .clang-format
│   ├── apps/          applications 01 to 11
│   ├── common/        generic drivers
│   ├── docs/          Doxygen main page and images
│   ├── scripts/       format_cxx.sh, Doxyfile and theme
│   └── tools/         dfu.py, fwhash.py, png2c.py, tamper.py, ttf2c.py
├── stm32f7508-dk/     submodule: .clang-format, LICENSE, README.md, board.c,
│                      board.h, board.mk, linker/, mcu.h, startup.c
└── tests/
```

After:

```text
.
├── Makefile
├── dev/
│   └── apps/
├── stm32f7508-dk/     submodule, existing files unchanged in place
│   └── board/
│       ├── common/
│       ├── docs/
│       ├── scripts/
│       └── tools/
└── tests/
```

| Old path (main repository) | New path | Files |
|:--|:--|:-:|
| `dev/common/` | `stm32f7508-dk/board/common/` | 32 |
| `dev/docs/` | `stm32f7508-dk/board/docs/` | 2 |
| `dev/scripts/` | `stm32f7508-dk/board/scripts/` | 8 |
| `dev/tools/` | `stm32f7508-dk/board/tools/` | 5 |
| `dev/.clang-format` | removed: `stm32f7508-dk/.clang-format` is the same style | 1 |

The files are copied as they are (plain copy, the history stays readable in
the main repository), then their paths are corrected in later sub-steps.

## 3. Acceptance criteria

The criteria are set on 02/12/2026. No criterion is added without an
explicit decision of the developer. The proofs will be in section 9.

| # | Criterion | Proof |
|:-:|:--|:--|
| C1 | `board/common`, `board/docs`, `board/scripts` and `board/tools` of the submodule hold the files of `dev/` at `e1a7086`, unchanged except for the path corrections of section 5 | `diff -r` against an archive of `e1a7086` |
| C2 | The main repository no longer holds `dev/common`, `dev/docs`, `dev/scripts`, `dev/tools` nor `dev/.clang-format`; `dev/apps` and `tests/` are unchanged | `git ls-files`, `git diff --stat e1a7086` |
| C3 | The 18 images other than hil-bench keep their sha256; hil-bench builds | `sha256sum -c work/phaseL_ref.sha256` after `make clean all` |
| C4 | `format_cxx.sh --check` passes; Doxygen builds without a new warning, into a scratch folder, never with `make documentation` | Command outputs |
| C5 | Outside the documents of section 1, no reference to `dev/common`, `dev/docs`, `dev/scripts` nor `dev/tools` is left; `make -n <app>-dfu` calls `board/tools/dfu.py` | `git grep`, `make -n` |
| C6 | The unit tests (92) and the TUI suite (518) pass; the Jenkins check is green, with the board stages, since the Makefile changes | pytest, Jenkins |

## 4. Design notes

- The drivers include each other from the root of `common/`
  (`#include "gpio/gpio.h"`), plus `mcu.h` and `defines.h`. Only the `-I`
  option changes: `-I$(DEV)/common` becomes `-I$(BOARD_DIR)/board/common`.
  No `#include` line changes.
- The code uses no `__FILE__`, `__DATE__` nor `__TIME__`, so the `.bin`
  files do not depend on the source paths: the sha256 of the 18 images is
  the proof that nothing else moved. hil-bench is left out because its
  build ID (`hil_build.h`) changes at every commit.
- `TOOLS` is defined by the root Makefile and used by `board.mk`
  (`board_dfu`): changing the definition is enough, `board.mk` is not
  edited.
- clang-format looks for `.clang-format` in the folder of the file and up.
  The files of the submodule find `stm32f7508-dk/.clang-format`. Once
  `dev/.clang-format` is removed, `dev/apps` finds none, so `format_cxx.sh`
  passes `--style=file:<submodule>/.clang-format` (clang-format 14).
- Every commit builds: copy first, switch the paths next, remove last. The
  copies in the submodule are found by `format_cxx.sh` and by Doxygen while
  `dev/` still exists; that overlap lasts until the removal step.

## 5. Files to update

Measured at `e1a7086` with `git grep` on the moved paths, outside the
documents of section 1.

| File | Reference |
|:--|:--|
| `Makefile` | `TOOLS`, `PROJECT_CFLAGS`, `image_srcs`, targets `documentation` and `format`, `help` text, comment of line 90 |
| `ci/scripts/build.sh` | `dev/scripts/format_cxx.sh --check` |
| `ci/README.md` | Build stage row |
| `dev/apps/10-touch-paint/README.md` | `dev/common/i2c`, `dev/common/touch` |
| `dev/apps/11-text-console/README.md` | `dev/common/...`, `dev/tools/ttf2c.py` command |
| `tests/host/hil/cases/test_text.py` | Docstring, `dev/common/font` |
| `tests/protocol.md` | Font header paths, table of `LCD_TEXT` |
| `stm32f7508-dk/board/common/font/font.h` | Comment, `dev/tools/ttf2c.py` |
| `stm32f7508-dk/board/docs/mainpage.md` | Comment, `dev/docs/images` |
| `stm32f7508-dk/board/docs/images/architecture.svg` | Label `dev/common` |
| `stm32f7508-dk/board/scripts/Doxyfile` | `INPUT`, main page, images, theme |
| `stm32f7508-dk/board/scripts/format_cxx.sh` | Usage, scanned folders, `--style=file:` |
| `stm32f7508-dk/README.md` | Contents and contract with `../dev` |
| `stm32f7508-dk/.clang-format` | Comment naming `dev/` (content of the style unchanged) |

## 6. Working rules

- Issue: #160. Phase branch `phaseL-layout/integration`, created from
  `develop` `e1a7086`; one sub-branch `phaseL-layout/<task>` per file, one
  pull request into the phase branch at the end, then one into `develop`.
- One file per sub-branch, with `\version` +1, `\date` and an English
  history line. Agreed exceptions: one commit per folder for the copies
  into the submodule and for the removals in the main repository.
- Commits `<type>[file] : description`, no co-author line.
- Submodule: branch in `stm32f7508-dk`, merge into its `main`, push,
  delete the branch; then the pointer is committed in the main repository
  on a sub-branch.
- No direct push to `main`, `develop` nor `phase*/integration`. The
  developer merges on GitHub. During a Jenkins check, the TUI and miniterm
  are closed and the touch panel is not touched.
- `make documentation` is never run: it wipes `work/doc`.

## 7. Steps

Each step got its own plan, validated before it started. All are done on
02/12/2026; the sub-branches of the main repository follow each other, each
created from the previous one.

| # | Where | Content | Commits |
|:--|:--|:--|:--|
| L0 | Main | Phase branch from `develop` `e1a7086`, issue #160, reference `work/phaseL_ref.sha256` (equal to `phaseK_ref.sha256`, 18 OK) | none |
| L1 | Main | This document 1.0 | `d909b71` |
| L2 | Submodule | Copies `board/common`, `board/docs`, `board/scripts`, `board/tools`, one commit per folder, merged into its `main` and pushed | `cab58cf`, `8cde97a`, `3f118ab`, `7796ebf`, merge `05c9be0` |
| L3 | Main | Submodule pointer `51bd1c3` → `05c9be0` | `e354783` |
| L4 | Main | `Makefile` 1.20: `SHARED`, `COMMON`, `TOOLS`, `SCRIPTS` in `$(BOARD_DIR)/board` | `1500cfe` |
| L5 | Main | `ci/scripts/build.sh` 1.2: format check with the script of the submodule | `28afc20` |
| L6 | Submodule | `format_cxx.sh` 1.1 (`--style=file:` of the board folder), `Doxyfile` 1.4, `mainpage.md`, `architecture.svg`, `font.h` 1.1, `README.md`, `.clang-format` (comment), `board.h` 1.3, `mcu.h` 1.9 (comments), one branch each, merged into its `main` and pushed; then the pointer `05c9be0` → `582c59f` | submodule `582c59f`; main `4b83f6e` |
| L7 | Main | `test_text.py` 1.1: font headers read from the submodule | `44a741a` |
| L8 | Main | `git rm` of `dev/common`, `dev/docs`, `dev/scripts`, `dev/tools`, `dev/.clang-format`, one commit per folder | `09bc76d`, `3994f9a`, `590ab81`, `f39cbe1`, `c31161d` |
| L9 | Main | `ci/README.md` 1.7, `10-touch-paint/README.md` 1.1, `11-text-console/README.md` 1.1, `tests/protocol.md` 1.18 | `42e64d2`, `be83a32`, `dfc9dfa`, `9950854` |
| L10 | Main | This document 1.1; one pull request from the last sub-branch into `develop` | this commit |

## 8. Phase M (for the record)

CMake replaces the Makefile entirely: one `CMakeLists.txt` per application
and per firmware test image (`tests/firmware/hil_bench`,
`tests/firmware/uart_diag`), the board description in the submodule, and
the bench (`programmer.py`, `runner.py`, `bench.yaml`) and the CI scripts
moved to the CMake commands. The Python tests stay run by pytest, not by
ctest. The generator is "Unix Makefiles" while ninja is not installed. The
proof is the same: the sha256 of the images built by CMake equal those of
`work/phaseL_ref.sha256`.

## 9. Proofs

Measured on 02/12/2026 at the last sub-branch (`9950854` plus this
document), submodule at `582c59f`, from a clean build.

| # | Measure | Result |
|:-:|:--|:--|
| C1 | `git archive e1a7086` of the four `dev/` folders, then `diff -rq` with `stm32f7508-dk/board/` | Only the 5 files corrected in L6 differ: `font.h`, `architecture.svg`, `mainpage.md`, `Doxyfile`, `format_cxx.sh`; the 42 others are identical |
| C2 | `ls -A dev`; `git diff --stat e1a7086 -- dev/apps tests` | `apps` only; 4 files: the READMEs of 10 and 11, `test_text.py`, `tests/protocol.md` |
| C3 | `make clean`, `make all`, `sha256sum -c work/phaseL_ref.sha256` | 0 warning, 0 error, 18 OK; hil-bench builds |
| C4 | `stm32f7508-dk/board/scripts/format_cxx.sh --check` | 46 files checked (75 while both copies existed); passes without `dev/.clang-format`, where the 1.0 script fails |
| C4 | Doxygen with `@INCLUDE` of `board/scripts/Doxyfile`, output in a scratch folder | 2 warning lines, the same as with `dev/scripts/Doxyfile` at `e1a7086` (two `\ref` to `work/doc_zak`); main page, image, logo and fonts present |
| C5 | `git grep -E "dev/(common|docs|scripts|tools)"` outside the documents of section 1 | No match |
| C5 | `make -n 01-blink-dfu 09-securebootloader-tamper`; build log of 09 | `stm32f7508-dk/board/tools/dfu.py`, `tamper.py` and `fwhash.py` |
| C5 | `ttf2c.py` command of `11-text-console/README.md`, `--out` in a scratch folder | Same bytes as `board/common/font/mono_8x16_4bpp.h` |
| C6 | `python3 -E -m pytest tests/host/hil -m unit -q` | 92 passed |
| C6 | `python3 -E -m pytest tests/host/hil --collect-only -q` | 384 collected |
| C6 | `python3 -E -m pytest tests/host/tui -q` | 518 passed, 27 deselected |
| C6 | Jenkins `continuous-integration/jenkins/pr-merge` | Result in the pull request of step L10, with the board stages (the Makefile changes) |

### 9.1 Changes to the plan

- **Target layout.** Decided before 1.0: the existing files of the
  submodule stay in place, a new `board/` folder receives `common`, `docs`,
  `scripts` and `tools`.
- **Order of the steps.** The scripts and the CI were corrected before the
  removal of `dev/`, so that every commit builds and passes the format
  check: L5 (`build.sh`) and L6 (submodule) come before L8 (removal).
- **L6 extended.** `board.h` and `mcu.h`, at the root of the submodule,
  named `dev/common` in a comment; the developer agreed to fix them (comment
  only, binaries unchanged). `.clang-format` of the submodule changed in its
  comment only.
- **L7 added.** `test_text.py` read the font headers from `dev/common/font`
  when imported: without it, the collection, and so the Build stage of
  Jenkins, would have failed after the removal.
- **L9.** A relative link to `OFL.txt` in the README of 11, missed by the
  path search of 1.0, was fixed as well.
- **L8.** The five removal commits were made before the developer's review
  of the checks, against the working rules; the checks passed and the
  developer accepted them afterwards.
- **Pull request.** One pull request from the last sub-branch straight into
  `develop`, chosen by the developer to run Jenkins once; the phase branch
  `phaseL-layout/integration` is deleted unused.
