# SPDX-License-Identifier: MIT
# /*!
# ****************************
# \file       docs/hil_tui_test_uart.tape
# \brief      VHS script that runs the UART RX tests T1-T8 in the HIL TUI, after their Purpose.
#
# \author     Z. BEN-AKKA
# \version    1.0
# \date       17/12/2026
#
# \details
#   Records the real TUI on the real board: Tests tab, the family
#   "UART RX T1-T8" marked, its Purpose window scrolled from T1 to T8 and
#   closed, then Run. The run flashes the uart_diag echo image and plays
#   T1 to T8; at its end the board holds uart_diag, the TUI offers to flash
#   hil-bench back, the tape answers Yes and ends on the session connected
#   again. Needs vhs, ttyd and ffmpeg, the board connected, and the TUI and
#   miniterm closed. From the repository root:
#     vhs docs/hil_tui_test_uart.tape
#   Output: docs/hil_tui_test_uart.gif. The key path follows the focus
#   order of tests/tui/ui/tests_pane.py: from Disconnect, 2 Tab to the
#   tree; the tree hides its root, so the first Down reaches pytest, then
#   its 14 files, then the family (16 Down); Space marks it and Enter
#   folds it, the cursor stays on it so Purpose lists T1 to T8 (12 Down
#   reach T8 in the window); from the tree, 4 Tab to
#   Purpose (results log, Run, Options; Stop is disabled); from Purpose,
#   2 Shift+Tab back to Run. One Down at a time in the tree.
#
# \section hil_tui_test_uart_tape_version_history Version history
# | Version | Date       | Author      | Description      |
# |:-------:|:----------:|:------------|:-----------------|
# | 1.0     | 17/12/2026 | Z. BEN-AKKA | Initial version. |
# ****************************
# */

Output docs/hil_tui_test_uart.gif

Require python3

Set Shell "bash"
Set FontSize 14
Set Width 1300
Set Height 720
Set Padding 10
Set TypingSpeed 50ms
Set WaitTimeout 300s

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

# Down to the family "UART RX T1-T8": pytest, its 14 files, the family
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
Sleep 150ms
Down
Sleep 1s

# Mark the family: its 8 tests
Space
Wait+Screen /Will run  UART RX T1 .*T8/
Sleep 1s

# Enter on the family line (it folds its 8 tests); the cursor stays on it,
# so Purpose lists T1 to T8
Enter
Sleep 1500ms

# Purpose button: results log, Run, Options, Purpose
Tab 4
Sleep 1s
Enter
Wait+Screen /Expected/
Sleep 2s

# Scroll the window from T1 down to T8 (12 steps reach the end)
Down
Sleep 300ms
Down
Sleep 300ms
Down
Sleep 300ms
Down
Sleep 300ms
Down
Sleep 300ms
Down
Sleep 300ms
Down
Sleep 300ms
Down
Sleep 300ms
Down
Sleep 300ms
Down
Sleep 300ms
Down
Sleep 300ms
Down
Sleep 2s

# Close the window: the focus is back on Purpose; Options, then Run
Escape
Sleep 1s
Shift+Tab
Sleep 500ms
Shift+Tab
Sleep 1s
Enter

# Flash of uart_diag, then T1 to T8
Wait+Screen /passed 8/
Sleep 3s

# The board holds uart_diag: flash hil-bench back (No has the focus)
Wait+Screen /Flash hil-bench now\?/
Sleep 1500ms
Tab
Sleep 500ms
Enter
Wait+Screen / CONNECTED .*proto=/
Sleep 4s

# Quit off camera: the GIF ends on the session, never on the shell prompt
Hide
Ctrl+Q
Sleep 1s
