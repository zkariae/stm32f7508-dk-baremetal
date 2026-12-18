# SPDX-License-Identifier: MIT
# /*!
# ****************************
# \file       docs/hil_tui_export.tape
# \brief      VHS script that runs two pytest files in the HIL TUI, exports the report and reads it.
#
# \author     Z. BEN-AKKA
# \version    1.0
# \date       18/12/2026
#
# \details
#   Records the real TUI on the real board: Tests tab, test_led.py and
#   test_smoke.py marked (a short run), Run, then Export (ctrl+y, once the
#   verdict is shown and the session connected again): the message bar
#   and the Export box name report.md. Quit asks nothing, the report being
#   saved. The shell then shows report.md rendered by Rich through less,
#   scrolled from its title to its end. Needs vhs, ttyd and ffmpeg, the
#   board connected, and the TUI and miniterm closed. From the repository
#   root:
#     vhs docs/hil_tui_export.tape
#   Output: docs/hil_tui_export.gif, played 1.5 times faster (PlaybackSpeed);
#   the Sleeps on the screens to read are longer to make up for it. The
#   key path follows the focus order of tests/tui/ui/tests_pane.py: from
#   Disconnect, 2 Tab to the tree; the tree hides its root, so the first
#   Down reaches pytest, then its files in order (test_lcd, test_led, ...,
#   test_smoke the 11th); from the tree, 2 Tab to Run (results log, Run).
#   One Down at a time in the tree. The run adds a folder to
#   work/hil-results; R holds it for the shell, set off camera.
#
# \section hil_tui_export_tape_version_history Version history
# | Version | Date       | Author      | Description      |
# |:-------:|:----------:|:------------|:-----------------|
# | 1.0     | 18/12/2026 | Z. BEN-AKKA | Initial version. |
# ****************************
# */

Output docs/hil_tui_export.gif

Require python3
Require less

Set Shell "bash"
Set FontSize 14
Set Width 1300
Set Height 720
Set Padding 10
Set TypingSpeed 50ms
Set WaitTimeout 300s
Set PlaybackSpeed 1.5

# Start the TUI off camera: it opens /dev/ttyACM0 and resets the board.
# No Wait while hidden: the screen is matched once shown again.
Hide
Type "python3 tests/tui/hil_tui.py"
Enter
Sleep 10s
Show
# The status bar of a live, connected session: not DISCONNECTED, nor a shell
Wait+Screen / CONNECTED .*proto=/
Sleep 2s

# Tests tab, then the tree: the discovery collects the tests
Ctrl+O
Wait+Screen /tests found/
Sleep 1s
Tab 2
Sleep 500ms

# Down to test_led.py: pytest, test_lcd.py, test_led.py
Down
Sleep 150ms
Down
Sleep 150ms
Down
Sleep 800ms
Space
Sleep 1s

# Down to test_smoke.py: 8 files further
Down
Sleep 150ms
Down
Sleep 150ms
Down
Sleep 150ms
Down
Sleep 150ms
Down
Sleep 150ms
Down
Sleep 150ms
Down
Sleep 150ms
Down
Sleep 800ms
Space
Wait+Screen /Will run/
Sleep 2s

# Run: results log, then Run
Tab 2
Sleep 1s
Enter

# Flash of hil-bench, then the marked tests; the verdict line comes with
# the end of the run, then the TUI connects again: Export is active after it
Wait+Screen /PASS +pytest:/
Sleep 5s

# Export: the gauge, then the path of report.md in the box and the bar
Ctrl+Y
Wait+Screen /Export done/
Sleep 3s

# Quit: no question, the report is saved. Off camera at once: the shell
# left by the TUI would stay empty on screen
Ctrl+L
Sleep 300ms
Hide
Sleep 1500ms

# Off camera: the folder of the run, and a clear screen
Type 'R=$(ls -td work/hil-results/*/ | head -1); clear'
Enter
Sleep 1s
Show

# The report rendered by Rich, through less
Type 'python3 -m rich.markdown -c -w 120 "${R}report.md" | less -R'
Sleep 500ms
Enter
Wait+Screen /Test report/
Sleep 3s

# From the title down to the end of the report: about 58 lines on a screen
# of about 40, so 22 steps reach (END) without idle steps after it
Down@150ms 22
Wait+Screen /\(END\)/
Sleep 2s

# Leave less off camera: the GIF ends on the end of the report
Hide
Type "q"
Sleep 1s
