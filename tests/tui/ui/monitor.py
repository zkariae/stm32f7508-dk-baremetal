"""Traffic monitor of the TUI: the hil loggers shown live in a RichLog.

The session sends no event for the traffic: SerialAdapter already logs each
TX and RX line on hil.serial, Board the session start on hil.board and
Programmer each CMake target on hil.programmer (README.md section 3). A
MonitorHandler on the parent logger "hil" turns each record into a
MonitorLine and hands it to a sink. It runs in the thread that logged, the
session thread, so the application gives a sink that crosses to the UI
thread (app.call_from_thread(monitor.add, line)).

Nothing configures logging in the TUI process, so attach() lowers the "hil"
logger to INFO there and detach() restores it. pytest runs in its own
process: pytest.log and the cmake output do not change.

MonitorLine.created is the time of the log record, kept for the measure of
the display delay (C3). Text is written as rich Text, never as markup, so
received bytes such as "[FE]" show as they are. No command or test name.

Two views: "all" shows every line, "traffic" only TX, RX, the baud rate
changes (BAUD) and the test separators (TEST), with an arrow per direction.
Monitor holds one RichLog per view, each fed live by add() and bounded to
MAX_LINES; a switch only shows the other log, so it is instant and loses
nothing (rewriting 5000 lines took 1 to 1.6 s). The hidden log has a height
of 0, not display: none, so it keeps its width and renders as lines come.
The text of a separator comes from the caller. The title names the view.

Version: 1.2
Date: 03/12/2026
Author: Z. BEN-AKKA
History:
  1.0  09/11/2026  Initial version.
  1.1  01/12/2026  Full and TX/RX only views, baud rate and test separator lines.
  1.2  03/12/2026  Docstring: Programmer logs each CMake target.
"""

import logging
import time
from dataclasses import dataclass

from rich.text import Text
from textual.containers import Vertical
from textual.widgets import RichLog

LOGGER = "hil"  # Parent of hil.serial, hil.board and hil.programmer
MAX_LINES = 5000  # Lines kept on screen: memory and redraw stay bounded over a full suite
DIRECTIONS = ("TX", "RX")  # Message prefixes of hil.serial: "TX  <line>", "RX  <line>"
# Traffic prefixes: those of hil.serial, and "BAUD <rate>" of the TracedLink of
# rx_check/uart_rx_check.py, passed as they are by core/runner.py (_RX_TRACE)
TRAFFIC_PREFIXES = {"TX  ": "TX", "RX  ": "RX", "BAUD ": "BAUD"}
STYLES = {"TX": "bold cyan", "RX": "bold green", "INFO": "dim", "WARN": "bold yellow", "ERROR": "bold red",
          "BAUD": "bold yellow", "TEST": "bold"}
VIEWS = {"all": "all lines", "traffic": "TX/RX only"}  # View: title suffix
TRAFFIC_KINDS = frozenset({"TX", "RX", "BAUD", "TEST"})  # Kinds of the traffic view
ARROWS = {"TX": "→", "RX": "←", "BAUD": "⇄"}  # ASCII if the terminal fails: "->", "<-", "<>"
RULE = "──"  # Around a test separator


@dataclass(frozen=True)
class MonitorLine:
    """One displayed line: kind is TX, RX, BAUD, TEST, INFO, WARN or ERROR; created is time.time()."""

    created: float
    kind: str
    text: str


def split_traffic(text: str) -> tuple | None:
    """(kind, rest) of a TX, RX or BAUD message, None for any other text."""
    for prefix, kind in TRAFFIC_PREFIXES.items():
        if text.startswith(prefix) and text[len(prefix):]:
            return kind, text[len(prefix):]
    return None


def to_line(record: logging.LogRecord) -> MonitorLine:
    """MonitorLine of a log record: TX, RX and BAUD from their prefix, else from the level."""
    message = record.getMessage()
    traffic = split_traffic(message)
    if traffic is not None:
        return MonitorLine(record.created, *traffic)
    if record.levelno >= logging.ERROR:
        kind = "ERROR"
    elif record.levelno >= logging.WARNING:
        kind = "WARN"
    else:
        kind = "INFO"
    source = record.name.rpartition(".")[2]  # serial, board, programmer
    return MonitorLine(record.created, kind, f"{source}: {message}")


class MonitorHandler(logging.Handler):
    """Logging handler that hands each record to sink(MonitorLine)."""

    def __init__(self, sink):
        super().__init__(logging.INFO)
        self.sink = sink
        self._saved_level = None

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self.sink(to_line(record))
        except Exception:  # A closing UI must not break the session thread
            self.handleError(record)


def attach(handler: MonitorHandler) -> None:
    """Feed the handler with the hil loggers, at INFO in this process only."""
    logger = logging.getLogger(LOGGER)
    handler._saved_level = logger.level
    if logger.getEffectiveLevel() > logging.INFO:
        logger.setLevel(logging.INFO)
    logger.addHandler(handler)


def detach(handler: MonitorHandler) -> None:
    """Stop feeding the handler and restore the level found by attach()."""
    logger = logging.getLogger(LOGGER)
    logger.removeHandler(handler)
    if handler._saved_level is not None:
        logger.setLevel(handler._saved_level)
        handler._saved_level = None


def _clock(created: float) -> str:
    return time.strftime("%H:%M:%S", time.localtime(created)) + f".{int(created * 1000) % 1000:03d}"


def render_separator(line: MonitorLine) -> Text:
    """A test separator, the same in both views."""
    return Text(f"{RULE} {line.text} {RULE}", style=STYLES["TEST"], no_wrap=True)


def render(line: MonitorLine) -> Text:
    """Time, kind and text of a line, styled by kind (view "all")."""
    if line.kind == "TEST":
        return render_separator(line)
    text = Text(no_wrap=True)
    text.append(_clock(line.created), style="dim")
    text.append(f" {line.kind:<5} ", style=STYLES.get(line.kind, ""))
    text.append(line.text)
    return text


def render_traffic(line: MonitorLine) -> Text:
    """Time, arrow, kind and text of a traffic line (view "traffic")."""
    if line.kind == "TEST":
        return render_separator(line)
    style = STYLES.get(line.kind, "")
    text = Text(no_wrap=True)
    text.append(_clock(line.created), style="dim")
    text.append(f" {ARROWS.get(line.kind, ' ')} {line.kind:<4} ", style=style)
    text.append(line.text, style=style.replace("bold ", ""))
    return text


class Monitor(Vertical):
    """Live view of the bench traffic, one log per view; add() is called on the UI thread."""

    DEFAULT_CSS = """
    Monitor {
        border: round $primary;
        border-title-align: left;
    }
    Monitor > RichLog { height: 1fr; border: none; }
    Monitor > RichLog.hidden-view { height: 0; }  /* Not display: none, so it keeps its width and renders live */
    """

    def __init__(self, *, max_lines: int = MAX_LINES, **kwargs):
        super().__init__(**kwargs)
        self.logs = {view: RichLog(max_lines=max_lines, markup=False, highlight=False, wrap=False, id=f"log-{view}")
                     for view in VIEWS}
        self.view = "all"
        self.base_title = "Monitor"
        self._show_title()

    def compose(self):
        yield from self.logs.values()

    def on_mount(self) -> None:
        self._show_view()

    def add(self, line: MonitorLine) -> None:
        """Write the line in each view that shows it."""
        self.logs["all"].write(render(line), scroll_end=self.view == "all")
        if line.kind in TRAFFIC_KINDS:  # The hidden log scrolls to its end when shown
            self.logs["traffic"].write(render_traffic(line), scroll_end=self.view == "traffic")

    def set_view(self, view: str) -> None:
        """Show the log of the view and name the view in the title; no line is rewritten."""
        if view not in VIEWS:
            raise ValueError(f"unknown view {view!r}")
        self.view = view
        self._show_title()
        if self.is_mounted:
            self._show_view()

    def toggle_view(self) -> str:
        """Switch between the two views; returns the new one."""
        self.set_view("traffic" if self.view == "all" else "all")
        return self.view

    def set_base_title(self, title: str) -> None:
        self.base_title = title
        self._show_title()

    def _show_view(self) -> None:
        for view, log in self.logs.items():
            shown = view == self.view
            log.set_class(not shown, "hidden-view")
            log.can_focus = shown
        self.logs[self.view].scroll_end(animate=False)

    def _show_title(self) -> None:
        self.border_title = f"{self.base_title}  {VIEWS[self.view]}"
