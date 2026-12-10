# SPDX-License-Identifier: MIT
# /*!
# ****************************
# \file       docs/hil_tui_test_draw.tape
# \brief      VHS script that draws an LCD scene from the command pane of the HIL TUI.
#
# \author     Z. BEN-AKKA
# \version    1.0
# \date       10/12/2026
#
# \details
#   Drives the real TUI on the real board: LCD_INIT, then 92 drawing
#   requests sent from the free form of the Commands tab (LCD_FILL,
#   LCD_TEXT, LCD_LINE, LCD_CIRCLE) draw a house, a tree, a sun, clouds
#   and grass under the title "LCD Drawing Test". Four LCD_PIXEL requests
#   then read back a sun, roof, tree and sky pixel; the tape waits for
#   each value in the result. Needs vhs, ttyd and ffmpeg, the board
#   connected, and the TUI and miniterm closed. From the repository root:
#     vhs docs/hil_tui_test_draw.tape
#   Output: docs/hil_tui_test_draw.gif. The key path follows the focus
#   order of tests/tui/ui/commands_pane.py: list, form, free line, Free
#   form, Send. Disconnect has the focus after the start, as in
#   hil_tui_test_led.tape.
#   The list follows CAPS: Down from HELLO to LCD_INIT is 10, the LCD
#   commands then follow the catalogue. Each highlight rebuilds the form
#   and a newer one cancels it: one Down or Up at a time, then a Wait on
#   the form title before Tab. The free form stays ticked from
#   one command to the next; Ctrl+U clears its line, Enter sends it. The
#   TUI queues the requests, so none is lost while one is answered.
#   LCD_TEXT data is the hexadecimal of its text, as on the wire.
#
# \section hil_tui_test_draw_tape_version_history Version history
# | Version | Date       | Author      | Description      |
# |:-------:|:----------:|:------------|:-----------------|
# | 1.0     | 10/12/2026 | Z. BEN-AKKA | Initial version. |
# ****************************
# */

Output docs/hil_tui_test_draw.gif

Require python3

Set Shell "bash"
Set FontSize 14
Set Width 1300
Set Height 720
Set Padding 10
Set TypingSpeed 10ms
Set WaitTimeout 60s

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

# Commands tab: Disconnect, tabs, then the command list on HELLO
Tab 2
Sleep 500ms
Down
Sleep 400ms
Down
Sleep 400ms
Down
Sleep 400ms
Down
Sleep 400ms
Down
Sleep 400ms
Down
Sleep 400ms
Down
Sleep 400ms
Down
Sleep 400ms
Down
Sleep 400ms
Down
Sleep 400ms
Wait+Screen /LCD_INIT  .*\(protocol\.md/
Sleep 1s

# LCD_INIT has no argument: tick Free form (form, then the box), back to
# its empty line, and send it
Tab 2
Sleep 500ms
Space
Sleep 1s
Shift+Tab
Sleep 500ms
Enter
Wait+Screen /Result  LCD_INIT/
Sleep 1s

# LCD_FILL: back to the list, then its free line
Shift+Tab
Shift+Tab
Sleep 500ms
Down
Sleep 400ms
Down
Sleep 400ms
Down
Sleep 400ms
Down
Sleep 400ms
Down
Sleep 400ms
Wait+Screen /LCD_FILL  .*\(protocol\.md/
Sleep 500ms
Tab 2
Sleep 500ms
Ctrl+U
Type "color=0xE77F"
Enter
Sleep 300ms

# Title and its underline

# LCD_TEXT: back to the list, then its free line
Shift+Tab
Shift+Tab
Sleep 500ms
Down
Sleep 400ms
Down
Sleep 400ms
Down
Sleep 400ms
Down
Sleep 400ms
Wait+Screen /LCD_TEXT  .*\(protocol\.md/
Sleep 500ms
Tab 2
Sleep 500ms
Ctrl+U
Type "x=176 y=10 font=4bpp color=0x001F bg=0xE77F data=4C43442044726177696E672054657374"
Enter
Sleep 300ms

# LCD_LINE: back to the list, then its free line
Shift+Tab
Shift+Tab
Sleep 500ms
Up
Sleep 400ms
Wait+Screen /LCD_LINE  .*\(protocol\.md/
Sleep 500ms
Tab 2
Sleep 500ms
Ctrl+U
Type "x0=10 y0=34 x1=469 y1=34 radius=2 color=0x001F"
Enter
Sleep 300ms

# Sun: disc and 8 rays
Ctrl+U
Type "x0=114 y0=90 x1=128 y1=90 radius=3 color=0xFE60"
Enter
Sleep 300ms
Ctrl+U
Type "x0=46 y0=90 x1=32 y1=90 radius=3 color=0xFE60"
Enter
Sleep 300ms
Ctrl+U
Type "x0=80 y0=124 x1=80 y1=138 radius=3 color=0xFE60"
Enter
Sleep 300ms
Ctrl+U
Type "x0=80 y0=56 x1=80 y1=42 radius=3 color=0xFE60"
Enter
Sleep 300ms
Ctrl+U
Type "x0=104 y0=114 x1=114 y1=124 radius=3 color=0xFE60"
Enter
Sleep 300ms
Ctrl+U
Type "x0=56 y0=114 x1=46 y1=124 radius=3 color=0xFE60"
Enter
Sleep 300ms
Ctrl+U
Type "x0=104 y0=66 x1=114 y1=56 radius=3 color=0xFE60"
Enter
Sleep 300ms
Ctrl+U
Type "x0=56 y0=66 x1=46 y1=56 radius=3 color=0xFE60"
Enter
Sleep 300ms

# Tree trunk, here to keep the lines together; nothing drawn before overlaps it
Ctrl+U
Type "x0=400 y0=205 x1=400 y1=248 radius=11 color=0x0000"
Enter
Sleep 300ms
Ctrl+U
Type "x0=400 y0=205 x1=400 y1=248 radius=8 color=0x8A22"
Enter
Sleep 300ms

# Sun disc: the rays start outside it

# LCD_CIRCLE: back to the list, then its free line
Shift+Tab
Shift+Tab
Sleep 500ms
Up
Sleep 400ms
Wait+Screen /LCD_CIRCLE  .*\(protocol\.md/
Sleep 500ms
Tab 2
Sleep 500ms
Ctrl+U
Type "x=80 y=90 radius=26 color=0xFE60"
Enter
Sleep 300ms

# Clouds: blue discs, then sky discs 4 px smaller leave the outline
Ctrl+U
Type "x=300 y=90 radius=20 color=0x001F"
Enter
Sleep 300ms
Ctrl+U
Type "x=332 y=76 radius=26 color=0x001F"
Enter
Sleep 300ms
Ctrl+U
Type "x=366 y=88 radius=20 color=0x001F"
Enter
Sleep 300ms
Ctrl+U
Type "x=330 y=98 radius=18 color=0x001F"
Enter
Sleep 300ms
Ctrl+U
Type "x=418 y=122 radius=12 color=0x001F"
Enter
Sleep 300ms
Ctrl+U
Type "x=438 y=113 radius=16 color=0x001F"
Enter
Sleep 300ms
Ctrl+U
Type "x=458 y=123 radius=12 color=0x001F"
Enter
Sleep 300ms
Ctrl+U
Type "x=300 y=90 radius=16 color=0xE77F"
Enter
Sleep 300ms
Ctrl+U
Type "x=332 y=76 radius=22 color=0xE77F"
Enter
Sleep 300ms
Ctrl+U
Type "x=366 y=88 radius=16 color=0xE77F"
Enter
Sleep 300ms
Ctrl+U
Type "x=330 y=98 radius=14 color=0xE77F"
Enter
Sleep 300ms
Ctrl+U
Type "x=418 y=122 radius=8 color=0xE77F"
Enter
Sleep 300ms
Ctrl+U
Type "x=438 y=113 radius=12 color=0xE77F"
Enter
Sleep 300ms
Ctrl+U
Type "x=458 y=123 radius=8 color=0xE77F"
Enter
Sleep 300ms

# Tree crown, outlined black and filled green
Ctrl+U
Type "x=378 y=178 radius=24 color=0x0000"
Enter
Sleep 300ms
Ctrl+U
Type "x=422 y=178 radius=24 color=0x0000"
Enter
Sleep 300ms
Ctrl+U
Type "x=400 y=156 radius=26 color=0x0000"
Enter
Sleep 300ms
Ctrl+U
Type "x=400 y=186 radius=22 color=0x0000"
Enter
Sleep 300ms
Ctrl+U
Type "x=378 y=178 radius=21 color=0x07E0"
Enter
Sleep 300ms
Ctrl+U
Type "x=422 y=178 radius=21 color=0x07E0"
Enter
Sleep 300ms
Ctrl+U
Type "x=400 y=156 radius=23 color=0x07E0"
Enter
Sleep 300ms
Ctrl+U
Type "x=400 y=186 radius=19 color=0x07E0"
Enter
Sleep 300ms

# Chimney, behind the roof

# LCD_LINE: back to the list, then its free line
Shift+Tab
Shift+Tab
Sleep 500ms
Down
Sleep 400ms
Wait+Screen /LCD_LINE  .*\(protocol\.md/
Sleep 500ms
Tab 2
Sleep 500ms
Ctrl+U
Type "x0=236 y0=104 x1=236 y1=136 radius=11 color=0x0000"
Enter
Sleep 300ms
Ctrl+U
Type "x0=236 y0=104 x1=236 y1=136 radius=8 color=0x8A22"
Enter
Sleep 300ms

# House walls: white bands, black outline
Ctrl+U
Type "x0=130 y0=172 x1=250 y1=172 radius=10 color=0xFFFF"
Enter
Sleep 300ms
Ctrl+U
Type "x0=130 y0=190 x1=250 y1=190 radius=10 color=0xFFFF"
Enter
Sleep 300ms
Ctrl+U
Type "x0=130 y0=208 x1=250 y1=208 radius=10 color=0xFFFF"
Enter
Sleep 300ms
Ctrl+U
Type "x0=130 y0=226 x1=250 y1=226 radius=10 color=0xFFFF"
Enter
Sleep 300ms
Ctrl+U
Type "x0=130 y0=238 x1=250 y1=238 radius=10 color=0xFFFF"
Enter
Sleep 300ms
Ctrl+U
Type "x0=120 y0=162 x1=120 y1=248 radius=2 color=0x0000"
Enter
Sleep 300ms
Ctrl+U
Type "x0=260 y0=162 x1=260 y1=248 radius=2 color=0x0000"
Enter
Sleep 300ms
Ctrl+U
Type "x0=120 y0=248 x1=260 y1=248 radius=2 color=0x0000"
Enter
Sleep 300ms

# Roof: red bands narrowing to the apex, black edges
Ctrl+U
Type "x0=186 y0=116 x1=194 y1=116 radius=3 color=0xF800"
Enter
Sleep 300ms
Ctrl+U
Type "x0=177 y0=121 x1=203 y1=121 radius=3 color=0xF800"
Enter
Sleep 300ms
Ctrl+U
Type "x0=168 y0=126 x1=212 y1=126 radius=3 color=0xF800"
Enter
Sleep 300ms
Ctrl+U
Type "x0=159 y0=131 x1=221 y1=131 radius=3 color=0xF800"
Enter
Sleep 300ms
Ctrl+U
Type "x0=150 y0=136 x1=230 y1=136 radius=3 color=0xF800"
Enter
Sleep 300ms
Ctrl+U
Type "x0=141 y0=141 x1=239 y1=141 radius=3 color=0xF800"
Enter
Sleep 300ms
Ctrl+U
Type "x0=132 y0=146 x1=248 y1=146 radius=3 color=0xF800"
Enter
Sleep 300ms
Ctrl+U
Type "x0=123 y0=151 x1=257 y1=151 radius=3 color=0xF800"
Enter
Sleep 300ms
Ctrl+U
Type "x0=114 y0=156 x1=266 y1=156 radius=3 color=0xF800"
Enter
Sleep 300ms
Ctrl+U
Type "x0=100 y0=160 x1=190 y1=110 radius=2 color=0x0000"
Enter
Sleep 300ms
Ctrl+U
Type "x0=190 y0=110 x1=280 y1=160 radius=2 color=0x0000"
Enter
Sleep 300ms
Ctrl+U
Type "x0=100 y0=160 x1=280 y1=160 radius=2 color=0x0000"
Enter
Sleep 300ms

# Window: blue panes, black frame and cross
Ctrl+U
Type "x0=147 y0=184 x1=165 y1=184 radius=10 color=0x001F"
Enter
Sleep 300ms
Ctrl+U
Type "x0=147 y0=198 x1=165 y1=198 radius=10 color=0x001F"
Enter
Sleep 300ms
Ctrl+U
Type "x0=136 y0=174 x1=176 y1=174 radius=2 color=0x0000"
Enter
Sleep 300ms
Ctrl+U
Type "x0=136 y0=208 x1=176 y1=208 radius=2 color=0x0000"
Enter
Sleep 300ms
Ctrl+U
Type "x0=136 y0=174 x1=136 y1=208 radius=2 color=0x0000"
Enter
Sleep 300ms
Ctrl+U
Type "x0=176 y0=174 x1=176 y1=208 radius=2 color=0x0000"
Enter
Sleep 300ms
Ctrl+U
Type "x0=156 y0=174 x1=156 y1=208 radius=2 color=0x0000"
Enter
Sleep 300ms
Ctrl+U
Type "x0=136 y0=191 x1=176 y1=191 radius=2 color=0x0000"
Enter
Sleep 300ms

# Door: brown, black frame, yellow knob
Ctrl+U
Type "x0=212 y0=190 x1=212 y1=238 radius=10 color=0x8A22"
Enter
Sleep 300ms
Ctrl+U
Type "x0=224 y0=190 x1=224 y1=238 radius=10 color=0x8A22"
Enter
Sleep 300ms
Ctrl+U
Type "x0=202 y0=180 x1=234 y1=180 radius=2 color=0x0000"
Enter
Sleep 300ms
Ctrl+U
Type "x0=202 y0=180 x1=202 y1=247 radius=2 color=0x0000"
Enter
Sleep 300ms
Ctrl+U
Type "x0=234 y0=180 x1=234 y1=247 radius=2 color=0x0000"
Enter
Sleep 300ms

# Grass: a band along the bottom, then spikes
Ctrl+U
Type "x0=0 y0=263 x1=479 y1=263 radius=10 color=0x07E0"
Enter
Sleep 300ms
Ctrl+U
Type "x0=14 y0=254 x1=14 y1=240 radius=3 color=0x07E0"
Enter
Sleep 300ms
Ctrl+U
Type "x0=46 y0=254 x1=46 y1=240 radius=3 color=0x07E0"
Enter
Sleep 300ms
Ctrl+U
Type "x0=78 y0=254 x1=78 y1=240 radius=3 color=0x07E0"
Enter
Sleep 300ms
Ctrl+U
Type "x0=110 y0=254 x1=110 y1=240 radius=3 color=0x07E0"
Enter
Sleep 300ms
Ctrl+U
Type "x0=142 y0=254 x1=142 y1=240 radius=3 color=0x07E0"
Enter
Sleep 300ms
Ctrl+U
Type "x0=174 y0=254 x1=174 y1=240 radius=3 color=0x07E0"
Enter
Sleep 300ms
Ctrl+U
Type "x0=206 y0=254 x1=206 y1=240 radius=3 color=0x07E0"
Enter
Sleep 300ms
Ctrl+U
Type "x0=238 y0=254 x1=238 y1=240 radius=3 color=0x07E0"
Enter
Sleep 300ms
Ctrl+U
Type "x0=270 y0=254 x1=270 y1=240 radius=3 color=0x07E0"
Enter
Sleep 300ms
Ctrl+U
Type "x0=302 y0=254 x1=302 y1=240 radius=3 color=0x07E0"
Enter
Sleep 300ms
Ctrl+U
Type "x0=334 y0=254 x1=334 y1=240 radius=3 color=0x07E0"
Enter
Sleep 300ms
Ctrl+U
Type "x0=366 y0=254 x1=366 y1=240 radius=3 color=0x07E0"
Enter
Sleep 300ms
Ctrl+U
Type "x0=398 y0=254 x1=398 y1=240 radius=3 color=0x07E0"
Enter
Sleep 300ms
Ctrl+U
Type "x0=430 y0=254 x1=430 y1=240 radius=3 color=0x07E0"
Enter
Sleep 300ms
Ctrl+U
Type "x0=462 y0=254 x1=462 y1=240 radius=3 color=0x07E0"
Enter
Sleep 300ms

# Door knob, last disc: the grass spikes stop below it

# LCD_CIRCLE: back to the list, then its free line
Shift+Tab
Shift+Tab
Sleep 500ms
Up
Sleep 400ms
Wait+Screen /LCD_CIRCLE  .*\(protocol\.md/
Sleep 500ms
Tab 2
Sleep 500ms
Ctrl+U
Type "x=226 y=216 radius=3 color=0xFE60"
Enter
Sleep 300ms

# Proof: read back a sun, roof, tree and sky pixel

# LCD_PIXEL: back to the list, then its free line
Shift+Tab
Shift+Tab
Sleep 500ms
Up
Sleep 400ms
Wait+Screen /LCD_PIXEL  .*\(protocol\.md/
Sleep 500ms
Tab 2
Sleep 500ms
Ctrl+U
Type "x=80 y=90"
Enter
Wait+Screen /color +0xFE60/
Sleep 2s
Ctrl+U
Type "x=190 y=140"
Enter
Wait+Screen /color +0xF800/
Sleep 2s
Ctrl+U
Type "x=400 y=160"
Enter
Wait+Screen /color +0x07E0/
Sleep 2s
Ctrl+U
Type "x=20 y=120"
Enter
Wait+Screen /color +0xE77F/
Sleep 2s
Sleep 1s

# Quit off camera: the GIF ends on the last value, never on the shell prompt
Hide
Ctrl+Q
Sleep 1s
