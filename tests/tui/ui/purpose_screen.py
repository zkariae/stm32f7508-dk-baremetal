"""Purpose window of the TUI: what the UART RX tests prove, check and expect.

Built from the items found by core/suites.py and the texts of
core/purposes.py, so no test id and no description is written here: one
block per item, with its id, its title, its Purpose, Checks and Expected
lines and, when it has some, the tests it runs after. An item without an
entry shows "no description" in red, and an error of the purposes file is
shown at the top: a data error never stops the TUI.

Every text is written as Rich Text, never as markup, so received bytes such
as [FE] show as they are. The list scrolls with the arrow keys. The window
closes with Close, Escape or Enter, and returns None.

Version: 1.1
Date: 01/12/2026
Author: Z. BEN-AKKA
History:
  1.0  01/12/2026  Initial version.
  1.1  01/12/2026  The list takes at most 70% of the height: Close stays on screen at 80x24.
"""

from rich.table import Table
from rich.text import Text
from textual import on
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Static

from core.purposes import DEFAULT_FILE, Purposes

LABELS = (("Purpose", "purpose"), ("Checks", "checks"), ("Expected", "expected"))


class PurposeScreen(ModalScreen[None]):
    """One block per item; Close."""

    DEFAULT_CSS = """
    PurposeScreen { align: center middle; background: #000080 70%; }
    PurposeScreen > Vertical {
        width: 84; max-width: 100%; height: auto; max-height: 100%; padding: 1 2; background: $surface;
    }
    PurposeScreen #heading { text-style: bold; }
    PurposeScreen #file-error { color: $error; height: auto; }
    PurposeScreen #entries { height: auto; max-height: 70vh; }  /* Close stays on screen at 80x24 */
    PurposeScreen .entry { height: auto; margin-top: 1; }
    PurposeScreen #buttons { height: auto; margin-top: 1; align-horizontal: right; }
    """
    BINDINGS = [("escape", "close", "Close"), ("enter", "close", "Close")]

    def __init__(self, heading: str, items: list, purposes: Purposes, error: str = ""):
        super().__init__()
        self.heading = heading
        self.items = list(items)
        self.purposes = purposes
        self.error = error

    def compose(self) -> ComposeResult:
        with Vertical():
            yield Static(Text(self.heading), id="heading")
            if self.error:
                yield Static(Text(self.error), id="file-error")
            with VerticalScroll(id="entries"):
                for index, item in enumerate(self.items):
                    yield Static(self.block(item), id=f"entry-{index}", classes="entry")
            with Horizontal(id="buttons"):
                yield Button("< Close >", id="close", variant="primary")

    def on_mount(self) -> None:
        self.query_one("#entries").focus()  # Arrows scroll, Enter closes

    def block(self, item) -> Table:
        """Id and title, then the three texts of the item, or the line that says there are none."""
        grid = Table.grid(padding=(0, 2))
        grid.add_column(no_wrap=True)
        grid.add_column(ratio=1)
        grid.add_row(Text(item.id, style="bold"), Text(item.title))
        entry = self.purposes.get(item.id)
        if entry is None:
            grid.add_row(Text(""), Text(f"no description in {DEFAULT_FILE.name}", style="bold red"))
        else:
            for label, field in LABELS:
                grid.add_row(Text(label, style="bold cyan"), Text(getattr(entry, field)))
        if item.after:
            grid.add_row(Text(""), Text("Runs after " + " ".join(item.after), style="dim"))
        return grid

    @on(Button.Pressed, "#close")
    def action_close(self) -> None:
        self.dismiss(None)
