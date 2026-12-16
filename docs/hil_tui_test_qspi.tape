# SPDX-License-Identifier: MIT
# /*!
# ****************************
# \file       docs/hil_tui_test_qspi.tape
# \brief      VHS script that sends QSPI commands from the command pane of the HIL TUI.
#
# \author     Z. BEN-AKKA
# \version    1.1
# \date       15/12/2026
#
# \details
#   Drives the real TUI on the real board, from the free form of the
#   Commands tab: QSPI_ID, a read outside the test area, an erase and a
#   write there rejected with INVALID_ARGUMENT and the read unchanged, then
#   an erase of the test area, a dump of 176 erased bytes, 6 writes of 32
#   bytes of a message in hexadecimal and a dump that shows it back as text
#   with its crc32. Needs vhs, ttyd and ffmpeg, the board connected, and the
#   TUI and miniterm closed. From the repository root:
#     vhs docs/hil_tui_test_qspi.tape
#   Output: docs/hil_tui_test_qspi.gif. The key path follows the focus
#   order of tests/tui/ui/commands_pane.py, as in hil_tui_test_draw.tape.
#   The list follows CAPS: Down from HELLO to QSPI_ID is 4, then QSPI_READ,
#   QSPI_ERASE, QSPI_WRITE and QSPI_DUMP. One Down or Up at a time, then a
#   Wait on the form title before Tab. QSPI_ERASE and QSPI_WRITE are
#   destructive: the Yes or No box opens on No, Tab then Enter answers Yes.
#   The message is 176 bytes, crc32 0x8F84E12E (zlib).
#   VHS has no captions: the step titles are added afterwards by ffmpeg
#   from docs/hil_tui_test_qspi.ass, in a band below the TUI; its header
#   gives the command and how its times are measured.
#
# \section hil_tui_test_qspi_tape_version_history Version history
# | Version | Date       | Author      | Description                                 |
# |:-------:|:----------:|:------------|:--------------------------------------------|
# | 1.0     | 15/12/2026 | Z. BEN-AKKA | Initial version.                            |
# | 1.1     | 15/12/2026 | Z. BEN-AKKA | Point to the step captions added by ffmpeg. |
# ****************************
# */

Output docs/hil_tui_test_qspi.gif

Require python3

Set Shell "bash"
Set FontSize 14
Set Width 1300
Set Height 720
Set Padding 10
Set TypingSpeed 15ms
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
Wait+Screen /QSPI_ID  .*\(protocol\.md/
Sleep 1s

# 1. QSPI_ID has no argument: tick Free form (form, then the box), back to
# its empty line, and send it
Tab 2
Sleep 500ms
Space
Sleep 1s
Shift+Tab
Sleep 500ms
Enter
Wait+Screen /0x0018BA20/
Sleep 2s

# 2. QSPI_READ outside the test area: its data, and the text below it
Shift+Tab
Shift+Tab
Sleep 500ms
Down
Sleep 400ms
Wait+Screen /QSPI_READ  .*\(protocol\.md/
Sleep 500ms
Tab 2
Sleep 1s
Ctrl+U
Sleep 300ms
Type "addr=0x00FEFFE0 len=32"
Wait+Screen /args +addr=0x00FEFFE0 len=32/
Enter
Wait+Screen /Result  QSPI_READ/
Sleep 3s

# 3. QSPI_ERASE outside the test area: rejected
Shift+Tab
Shift+Tab
Sleep 500ms
Down
Sleep 400ms
Wait+Screen /QSPI_ERASE  .*\(protocol\.md/
Sleep 500ms
Tab 2
Sleep 1s
Ctrl+U
Sleep 300ms
Type "addr=0x00FE0000"
Wait+Screen /args +addr=0x00FE0000/
Enter
Wait+Screen /Send it\?/
Sleep 1s
Tab
Sleep 500ms
Enter
Wait+Screen /Result  QSPI_ERASE/
Wait+Screen /INVALID_ARGUMENT/
Sleep 3s

# 4. QSPI_WRITE outside the test area: rejected
Shift+Tab
Shift+Tab
Sleep 500ms
Down
Sleep 400ms
Wait+Screen /QSPI_WRITE  .*\(protocol\.md/
Sleep 500ms
Tab 2
Sleep 1s
Ctrl+U
Sleep 300ms
Type "addr=0x00FEFFE0 data=48656C6C6F"
Wait+Screen /args +addr=0x00FEFFE0 data=48656C6C6F/
Enter
Wait+Screen /Send it\?/
Sleep 1s
Tab
Sleep 500ms
Enter
Wait+Screen /Result  QSPI_WRITE/
Wait+Screen /INVALID_ARGUMENT/
Sleep 3s

# 5. QSPI_READ again: the same data, nothing was changed
Shift+Tab
Shift+Tab
Sleep 500ms
Up
Sleep 400ms
Up
Sleep 400ms
Wait+Screen /QSPI_READ  .*\(protocol\.md/
Sleep 500ms
Tab 2
Sleep 1s
Ctrl+U
Sleep 300ms
Type "addr=0x00FEFFE0 len=32"
Wait+Screen /args +addr=0x00FEFFE0 len=32/
Enter
Wait+Screen /Result  QSPI_READ/
Sleep 3s

# 6. QSPI_ERASE of the first block of the test area
Shift+Tab
Shift+Tab
Sleep 500ms
Down
Sleep 400ms
Wait+Screen /QSPI_ERASE  .*\(protocol\.md/
Sleep 500ms
Tab 2
Sleep 1s
Ctrl+U
Sleep 300ms
Type "addr=0x00FF0000"
Wait+Screen /args +addr=0x00FF0000/
Enter
Wait+Screen /Send it\?/
Sleep 1s
Tab
Sleep 500ms
Enter
Wait+Screen /Result  QSPI_ERASE/
Sleep 2s

# 7. QSPI_DUMP of the 176 bytes: erased, a dot for each 0xFF
Shift+Tab
Shift+Tab
Sleep 500ms
Down
Sleep 400ms
Down
Sleep 400ms
Wait+Screen /QSPI_DUMP  .*\(protocol\.md/
Sleep 500ms
Tab 2
Sleep 1s
Ctrl+U
Sleep 300ms
Type "addr=0x00FF0000 len=176"
Wait+Screen /args +addr=0x00FF0000 len=176/
Enter
Wait+Screen /0x00FF00A0  \.{16}/
Sleep 3s

# 8 to 13. QSPI_WRITE of the message, 32 bytes per request, in hexadecimal
Shift+Tab
Shift+Tab
Sleep 500ms
Up
Sleep 400ms
Wait+Screen /QSPI_WRITE  .*\(protocol\.md/
Sleep 500ms
Tab 2
Sleep 1s
Ctrl+U
Sleep 300ms
Type "addr=0x00FF0000 data=48656C6C6F2065766572796F6E652C20617320796F7520736565206865726520"
Wait+Screen /6565206865726520/
Enter
Wait+Screen /Send it\?/
Sleep 500ms
Tab
Sleep 300ms
Enter
Wait+Screen /Result  QSPI_WRITE/
Sleep 1s
Ctrl+U
Type "addr=0x00FF0020 data=492077726F74652074686973207465787420696E207468652074657374206172"
Wait+Screen /2074657374206172/
Enter
Wait+Screen /Send it\?/
Sleep 500ms
Tab
Sleep 300ms
Enter
Sleep 1s
Ctrl+U
Type "addr=0x00FF0040 data=6561206F6620746865205153504920666C617368206F66207468652053544D33"
Wait+Screen /7468652053544D33/
Enter
Wait+Screen /Send it\?/
Sleep 500ms
Tab
Sleep 300ms
Enter
Sleep 1s
Ctrl+U
Type "addr=0x00FF0060 data=3246373530382D444B20626F6172642C20333220627974657320706572207265"
Wait+Screen /7320706572207265/
Enter
Wait+Screen /Send it\?/
Sleep 500ms
Tab
Sleep 300ms
Enter
Sleep 1s
Ctrl+U
Type "addr=0x00FF0080 data=71756573742066726F6D207468652048494C2062656E6368205455492C207468"
Wait+Screen /205455492C207468/
Enter
Wait+Screen /Send it\?/
Sleep 500ms
Tab
Sleep 300ms
Enter
Sleep 1s
Ctrl+U
Type "addr=0x00FF00A0 data=656E2072656164206974206261636B2E"
Wait+Screen /6974206261636B2E/
Enter
Wait+Screen /Send it\?/
Sleep 500ms
Tab
Sleep 300ms
Enter
Sleep 2s

# 14. QSPI_DUMP of the 176 bytes: the message back as text, and its crc32
Shift+Tab
Shift+Tab
Sleep 500ms
Down
Sleep 400ms
Wait+Screen /QSPI_DUMP  .*\(protocol\.md/
Sleep 500ms
Tab 2
Sleep 1s
Ctrl+U
Sleep 300ms
Type "addr=0x00FF0000 len=176"
Wait+Screen /args +addr=0x00FF0000 len=176/
Enter
Wait+Screen /0x8F84E12E/
Wait+Screen /0x00FF00A0  en read it back\./
Sleep 6s

# Quit off camera: the GIF ends on the message, never on the shell prompt
Hide
Ctrl+Q
Sleep 1s
