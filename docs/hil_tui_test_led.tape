# SPDX-License-Identifier: MIT
# /*!
# ****************************
# \file       docs/hil_tui_test_led.tape
# \brief      VHS script that records a run of cases/test_led.py in the HIL TUI.
#
# \author     Z. BEN-AKKA
# \version    1.2
# \date       09/12/2026
#
# \details
#   Records the real TUI on the real board: it flashes hil-bench and runs
#   the 10 tests of cases/test_led.py, each shown PASS in green, then the
#   verdict. Needs vhs, ttyd and ffmpeg, the board connected, and the TUI
#   and miniterm closed. From the repository root:
#     vhs docs/hil_tui_test_led.tape
#   Output: docs/hil_tui_test_led.gif. The key path (Ctrl+O, 2 Tab from
#   Disconnect to the tree, 3 Down to cases/test_led.py, Space, Enter to
#   open it, 2 Tab to Run) follows the focus order of
#   tests/tui/ui/tests_pane.py.
#
# \section hil_tui_test_led_tape_version_history Version history
# | Version | Date       | Author      | Description                                          |
# |:-------:|:----------:|:------------|:-----------------------------------------------------|
# | 1.0     | 09/12/2026 | Z. BEN-AKKA | Initial version.                                     |
# | 1.1     | 09/12/2026 | Z. BEN-AKKA | Open cases/test_led.py once marked: its tests show.  |
# | 1.2     | 09/12/2026 | Z. BEN-AKKA | Renamed hil_tui_test_led (tape and GIF output).      |
# ****************************
# */

Output docs/hil_tui_test_led.gif

Require python3

Set Shell "bash"
Set FontSize 14
Set Width 1300
Set Height 720
Set Padding 10
Set TypingSpeed 50ms
Set WaitTimeout 180s

# Start the TUI off camera: it opens /dev/ttyACM0 and resets the board.
# No Wait while hidden: the screen is matched once shown again.
Hide
Type "python3 tests/tui/hil_tui.py"
Enter
Sleep 10s
Show
Wait+Screen /CONNECTED/
Sleep 2s

# Tests tab, then the tree: the discovery collects the tests
Ctrl+O
Wait+Screen /tests found/
Sleep 1s
# Disconnect has the focus after the start: tabs, then the tree
Tab 2
Sleep 500ms

# pytest, cases/test_lcd.py, cases/test_led.py; mark it
Down 3
Sleep 500ms
Space
Sleep 1s
# Open it: its 10 tests show, marked; the cursor stays on the file
Enter
Sleep 1500ms

# Results log, then Run
Tab 2
Sleep 500ms
Enter

# Flash of hil-bench, then the 10 tests; the TUI connects again at the end
Wait+Screen /passed 10/
Sleep 3s
Wait+Screen /CONNECTED/
Sleep 3s

# Quit off camera: the GIF ends on the verdict, never on the shell prompt
Hide
Ctrl+Q
Sleep 1s
