<!-- SPDX-License-Identifier: MIT -->
<!--
****************************
\file       work/doc_zak/phaseN_doxygen.md
\brief      Phase N: Doxygen navigation by layer.

\author     Z. BEN-AKKA
\version    1.1
\date       03/12/2026

\details
  Reference document of phase N. It records the findings, the target tree,
  the acceptance criteria, the design notes and decisions, the files to
  update, the working rules and the ordered sub-steps, so that the work can
  be resumed without any other context. Progress is tracked by issue #164,
  not in this file.

\section phaseN_doxygen_md_version_history Version history
| Version | Date       | Author      | Description                                       |
|:-------:|:----------:|:------------|:--------------------------------------------------|
| 1.0     | 03/12/2026 | Z. BEN-AKKA | Initial version.                                  |
| 1.1     | 03/12/2026 | Z. BEN-AKKA | Proofs of the criteria and changes to the plan.   |
****************************
-->

# Phase N — Doxygen navigation by layer

## 1. Purpose

The Doxygen HTML follows the files, not the project: a reader finds
neither the drivers by module nor the applications, and the navigation
tree shows noise. Measured with Doxygen 1.9.1 on `develop` `612d005`:

| Problem | Cause |
|:--|:--|
| Two "README" entries in the tree | The READMEs of 10-touch-paint and 11-text-console start with the header comment; Doxygen then names the page after the file |
| A "Namespaces" tab (`dfu`, `fwhash`, `png2c`, `tamper`, `ttf2c`) | `FILE_PATTERNS` holds `*.py`; each Python tool is a namespace |
| `_Static_assert()` listed as a global function | `font.c` (2) and `uart.c` (1): Doxygen 1.9.1 does not know this C11 keyword |
| No grouping by module | No `\defgroup` nor `\ingroup` in the code: the drivers only appear as a flat list of files and globals |
| No page for the applications 01 to 09 | They only appear as `main.c` files |
| 2 warnings | `\ref` to `work/doc_zak/phaseG_touch.md` and `phaseI_text.md`, while `work` is excluded |

Phase N reorganises the HTML by layer. Only comments, Markdown and the
Doxygen configuration change: no code, no build.

Out of scope:

- the HTML theme (`header.html`, `footer.html`, `theme.css`);
- Graphviz graphs (`HAVE_DOT` stays `NO`);
- the content of the READMEs of 10-touch-paint and 11-text-console: they
  stay written for GitHub.

## 2. Target tree

Agreed after the N0 prototype:

```text
STM32F7508-DK bare-metal          main page
├── Contents
│   ├── Applications              01-blink … 11-text-console, each with a link to its main.c
│   ├── Board                     board.c, board.h, mcu.h, startup.c
│   ├── Drivers                   boot, defines, delay, fb, gpio, i2c, led, ltdc, qspi, rcc, touch, uart (.h)
│   └── Text                      font.h, terminal.h, text.h
├── Host tools                    dfu, fwhash, png2c, tamper, ttf2c
├── Data Structures
└── Files
```

## 3. Acceptance criteria

| # | Criterion | How it is checked |
|:--|:--|:--|
| C1 | Doxygen gives no warning | Scratch Doxyfile (`@INCLUDE` of the submodule Doxyfile, output in the scratchpad): empty warning log |
| C2 | The tree is the one of section 2: no "README", no "Namespaces", no `_Static_assert` | `navtreedata.js` and the group files of the scratch output |
| C3 | Only comments change: the 18 reference binaries are byte-identical | `cmake --build --preset stm32f7508-dk`, then `sha256sum -c work/phaseM_ref.sha256`: 18 OK |
| C4 | The format check passes | `stm32f7508-dk/board/scripts/format_cxx.sh --check` |
| C5 | The developer checks the HTML in a browser | After N0 (done) and after N9 |

## 4. Design notes and decisions

What the N0 prototype showed on Doxygen 1.9.1, and the choices it led to:

- **A Markdown page takes its title from a `#` heading only on the first
  line.** Our Markdown files start with the SPDX comment and the header
  block, so the page keeps the file name ("README"). Commands inside an HTML
  comment are ignored, `<!--! ... -->` included. Decision: the READMEs are
  excluded from Doxygen (`EXCLUDE_PATTERNS = */README.md`) and stay
  unchanged for GitHub; each application gets its page from a
  `\page ... \ingroup applications` block in its `main.c`. For 10 and 11,
  the page points to the README. The README of the submodule leaves the
  documentation too: `mainpage.md` covers its content.
- **Hiding the Namespaces tab moves every Python function and constant to
  the root of the tree.** Decision: the tab stays and is renamed
  "Host tools" in `DoxygenLayout.xml`; the namespace members index is
  hidden. The Python headers do not change.
- **Pages put in a group become sections of the group page.** The
  Applications group is one page with one section per application; the tree
  points to each section.
- **Files go into a group with `\ingroup` in their `\file` block**, placed
  before `\author`. Only the headers of the drivers and of the text modules
  are grouped; their `.c` files stay under Files.
- **A page put in a group loses its paragraph breaks** (Doxygen 1.9.1
  joins them without a space). The `\page` block of each application is
  therefore one paragraph: the brief, then `Source: <app>/main.c.`, then
  for 07, 10 and 11 one more sentence.
- `PREDEFINED += "_Static_assert(x,y)="` removes the false function.
- The groups are defined in `stm32f7508-dk/board/docs/groups.md`.
- Known leftover: `mainpage.md` and `groups.md` appear in the file list.

## 5. Files to update

Submodule `stm32f7508-dk`:

| File | Change |
|:--|:--|
| `board/docs/groups.md` (new) | Groups Applications, Board, Drivers, Text |
| `board/scripts/Doxyfile` | 1.6: `_Static_assert`, `EXCLUDE_PATTERNS`, `LAYOUT_FILE` |
| `board/scripts/doxygen/DoxygenLayout.xml` (new) | Tabs: Contents, Host tools, Data Structures, Files |
| `mcu.h`, `board.h`, `board.c`, `startup.c` | `\ingroup board` |
| `board/common/defines.h` and the `.h` of boot, delay, fb, gpio, i2c, led, ltdc, qspi, rcc, touch, uart | `\ingroup drivers` |
| `board/common/font/font.h`, `text/text.h`, `terminal/terminal.h` | `\ingroup text` |
| `board/docs/mainpage.md` | Links to the groups and to the Host tools tab |

Main repository:

| File | Change |
|:--|:--|
| `dev/apps/*/main.c` (11 files) | A `\page app_<name> <name>` block with `\ingroup applications` |
| `work/doc_zak/phaseM_cmake.md` | 1.2: section 9, C6 rows (full HIL suite by the Jenkins check of PR #163, 11-text-console screen checked by the developer) |
| `work/doc_zak/phaseN_doxygen.md` | This document; 1.1 with the proofs |

## 6. Working rules

- Issue: #164. No phase branch: the sub-branches `phaseN-doxygen/<task>`
  follow each other, the first one created from `develop` `612d005`; one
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
  developer merges on GitHub.
- The CMake `documentation` target is never run by the assistant: it wipes
  `work/doc`. Doxygen runs only through a scratch Doxyfile with `@INCLUDE`.

## 7. Steps

| # | Where | Content | Commits |
|:--|:--|:--|:--|
| N0 | Scratchpad | Prototype on copies: 0 warning, tree of section 2. Done 03/12/2026, no commit | — |
| N1 | Main | Issue #164; this document 1.0 | `c00a013` |
| N2 | Submodule | `board/docs/groups.md` | `5275c9b` |
| N3 | Submodule | `board/scripts/Doxyfile` 1.6 | `a65e49b` |
| N4 | Submodule | `board/scripts/doxygen/DoxygenLayout.xml` | `8394906` |
| N5 | Submodule | `\ingroup` in 19 files, one branch each | 19 commits, `bfc5916` … `08c5ff9` |
| N6 | Submodule | `board/docs/mainpage.md`; merged into its `main` and pushed | `eafa944`; submodule pushed `1ea4b41` → `90efd8c` |
| N7 | Main | Submodule pointer | `baf2d73` |
| N8 | Main | `dev/apps/*/main.c`, 11 sub-branches | 11 commits, `995adfd` … `c226c59` |
| N9 | Main | This document 1.1 with the proofs | this commit |
| N10 | Main | `phaseM_cmake.md` 1.2; one pull request into `develop` | |

## 8. Proofs

Measured on `phaseN-doxygen/app-11` (`c226c59`), submodule `90efd8c`,
Doxygen 1.9.1.

| # | Result | Evidence |
|:--|:--|:--|
| C1 | Met | Scratch Doxyfile on the main repository and on the submodule alone (`INPUT = stm32f7508-dk`): both warning logs are empty |
| C2 | Met | `navtreedata.js`: main page, Contents, Host tools, Data Structures, Files. Groups: Applications 11 sections (01-blink … 11-text-console), Board 4 files, Drivers 12, Text 3. No "README" nor `_Static_assert` in the tree. "Namespaces" is left only as the label of a filter of the search box, outside the tree |
| C3 | Met | `sha256sum -c work/phaseM_ref.sha256`: 18 OK after N5, N7 and N8 |
| C4 | Met | `format_cxx.sh --check`: 46 files checked, no change |
| C5 | Met | The developer checked the HTML after N4, N6 and N8 |

### Changes to the plan

- N6: `mainpage.md` also links the `dev/apps/` bullet of "Shared code" to
  the Applications group, at the developer's request.
- N6: the Board sentence names `mcu.h`, `board.h`, `board.c` and
  `startup.c`; `linker/` is not in the group.
- N8: the `\page` block is one paragraph (section 4).
- N8: 07-lcd-logo-xip has no page of its own: it builds the same `main.c`
  as 07-lcd-logo, whose page mentions it.

### Known leftovers

- `mainpage.md` and `groups.md` appear in the file list.
- The Applications group page shows its brief twice: Doxygen repeats the
  brief of a group that has no detailed text.
