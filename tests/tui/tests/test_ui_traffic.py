"""Headless tests of the two monitor views and of the T1-T8 traffic, on the fake firmware.

No board. The monitor functions and widget are checked alone, then the
application on the fake bench of test_ui_commands with the fake runs of
test_faults; the runs send the events that core/runner.py sends for T1-T8
(test_start rx:<id>, log TX, RX and BAUD lines). Titles come from the real
UART RX plan (core/suites.py discover_rx()), so no test title is written here.

Checked: split_traffic() and to_line() type TX, RX and BAUD and nothing else;
the view "all" keeps the format of the first version; the view "TX/RX only"
shows an arrow and a colour per direction and [FE] as written; a separator is
the same in both views. The widget writes every line in "all" and only TEST,
BAUD, TX and RX in "traffic", fills the hidden view live at the same width,
keeps the last 5000 lines of each, names the view in its title and switches
at once. The application shows TX/RX only during a T1-T8 run with one
separator per test (id and title of the discovery, the id alone when it is
unknown) and BAUD lines, the flash output in "all" only; a pytest run or a
scenario brings "all" back; F8 and ctrl+s switch the view, from a field too,
without losing a line; the view stays after the run.

Not tested here: uart_rx_check.py and core/runner.py (unchanged by phase K,
test_runner.py), the display delay of a line (test_display_latency.py, which
runs on this monitor), the Purpose window (test_ui_purpose.py), and the
glyphs in a real terminal, checked by eye on the board.

Version: 1.0
Date: 02/12/2026
Author: Z. BEN-AKKA
History:
  1.0  02/12/2026  Initial version.
"""

import asyncio
import logging
import re
import time

import pytest

pytest.importorskip("textual")

from textual.app import App  # noqa: E402
from textual.widgets import Input  # noqa: E402

import test_faults as faults  # noqa: E402
import test_ui_commands as ui  # noqa: E402
from core import suites  # noqa: E402
from core.session import State  # noqa: E402
from ui import monitor as monitor_module  # noqa: E402
from ui import tests_pane  # noqa: E402  (the module: pytest would try to collect the class TestsPane)
from ui.app import ConfirmScreen, HilApp  # noqa: E402
from ui.monitor import MAX_LINES, Monitor, MonitorLine, render, render_traffic, split_traffic, to_line  # noqa: E402

pytestmark = pytest.mark.ui

RX = suites.discover_rx()
T0 = 1764590400.123
CLOCK = r"\d\d:\d\d:\d\d\.\d{3}"


def line(kind: str, text: str, offset: float = 0.0) -> MonitorLine:
    return MonitorLine(T0 + offset, kind, text)


def styles(text) -> str:
    return " ".join(str(span.style) for span in text.spans)


# Functions

SPLIT = {
    "TX  a": ("TX", "a"),
    "RX  [FE]": ("RX", "[FE]"),
    "BAUD 9600": ("BAUD", "9600"),
    "TXT x": None,
    "TX": None,
    "TX  ": None,
    "BAUD ": None,
    "BAUDRATE 9600": None,
    "serial: BAUD 9600": None,
}


@pytest.mark.parametrize("text, expected", SPLIT.items(), ids=[repr(key) for key in SPLIT])
def test_split_traffic(text, expected):
    assert split_traffic(text) == expected


def record(message: str, level: int = logging.INFO, name: str = "hil.serial") -> logging.LogRecord:
    return logging.LogRecord(name, level, __file__, 0, message, None, None)


def test_to_line():
    assert (to_line(record("TX  CMD id=1")).kind, to_line(record("TX  CMD id=1")).text) == ("TX", "CMD id=1")
    assert (to_line(record("RX  READY")).kind, to_line(record("RX  READY")).text) == ("RX", "READY")
    assert (to_line(record("BAUD 115200")).kind, to_line(record("BAUD 115200")).text) == ("BAUD", "115200")
    other = to_line(record("session started", name="hil.board"))
    assert (other.kind, other.text) == ("INFO", "board: session started")
    assert to_line(record("slow", logging.WARNING)).kind == "WARN"
    assert to_line(record("lost", logging.ERROR)).kind == "ERROR"


@pytest.mark.parametrize("kind", ["TX", "RX", "INFO", "WARN", "ERROR"])
def test_view_all_keeps_its_format(kind):
    """Time, kind on 5 columns, text: as in the first version of the monitor."""
    assert re.fullmatch(rf"{CLOCK} {kind:<5} some text", render(line(kind, "some text")).plain)


TRAFFIC = {"TX": ("→", "cyan"), "RX": ("←", "green"), "BAUD": ("⇄", "yellow")}


@pytest.mark.parametrize("kind", TRAFFIC)
def test_view_traffic_arrow_and_colour(kind):
    arrow, colour = TRAFFIC[kind]
    text = render_traffic(line(kind, "[FE]"))
    assert re.fullmatch(rf"{CLOCK} {arrow} {kind:<4} \[FE\]", text.plain)
    assert colour in styles(text)


def test_separator_same_in_both_views():
    separator = line("TEST", "T9 Some title")
    assert render(separator).plain == render_traffic(separator).plain == "── T9 Some title ──"


# The widget alone

class Host(App):
    def compose(self):
        yield Monitor()


def widget(scenario, size=(100, 30)):
    async def main():
        app = Host()
        async with app.run_test(size=size) as pilot:
            await pilot.pause()
            await scenario(pilot, app.query_one(Monitor))

    asyncio.run(main())


def shown(monitor: Monitor, view: str) -> list:
    return ["".join(segment.text for segment in strip).rstrip() for strip in monitor.logs[view].lines]


MIXED = [line("INFO", "programmer: make uart-diag-flash", 0), line("TEST", "T9 Title", 1),
         line("BAUD", "9600", 2), line("TX", "\\x00", 3), line("RX", "[FE]", 4), line("BAUD", "115200", 5),
         line("TX", "RECOVERY_OK", 6), line("RX", "RECOVERY_OK", 7), line("WARN", "serial: slow", 8)]


def test_each_view_gets_its_lines_in_order():
    async def scenario(pilot, monitor):
        for item in MIXED:
            monitor.add(item)
        await pilot.pause()
        assert len(shown(monitor, "all")) == len(MIXED)
        traffic = shown(monitor, "traffic")
        assert traffic[0] == "── T9 Title ──"
        assert [row.split()[2] for row in traffic[1:]] == ["BAUD", "TX", "RX", "BAUD", "TX", "RX"]
        assert traffic[3].endswith("[FE]")
        assert not any("uart-diag-flash" in row or "slow" in row for row in traffic)

    widget(scenario)


def test_hidden_view_fills_live_at_full_width():
    async def scenario(pilot, monitor):
        long = line("RX", "y" * 150)
        monitor.add(long)
        await pilot.pause()
        hidden = monitor.logs["traffic"]
        assert hidden.region.height == 0  # Hidden, yet sized
        assert not hidden._deferred_renders and len(hidden.lines) == 1
        assert hidden.lines[0].cell_length == len(render_traffic(long).plain)
        assert monitor.logs["all"].lines[0].cell_length == len(render(long).plain)

    widget(scenario)


def test_switch_title_focus_and_end():
    async def scenario(pilot, monitor):
        assert monitor.view == "all" and monitor.border_title == "Monitor  all lines"
        for offset in range(60):
            monitor.add(line("TX", f"line {offset}", offset))
        assert monitor.toggle_view() == "traffic"
        await pilot.pause()
        assert monitor.border_title == "Monitor  TX/RX only"
        assert monitor.logs["all"].region.height == 0 and monitor.logs["traffic"].region.height > 0
        assert monitor.logs["traffic"].can_focus and not monitor.logs["all"].can_focus
        traffic = monitor.logs["traffic"]
        assert traffic.scroll_y == traffic.max_scroll_y > 0  # Shown at its end
        monitor.set_base_title("Monitor (keys)")
        assert monitor.border_title == "Monitor (keys)  TX/RX only"
        assert monitor.toggle_view() == "all"
        with pytest.raises(ValueError):
            monitor.set_view("unknown")
        assert monitor.view == "all"

    widget(scenario)


def test_each_view_keeps_the_last_lines():
    async def scenario(pilot, monitor):
        for index in range(MAX_LINES + 10):
            monitor.add(line(("TX", "INFO")[index % 2], f"line {index}", index))
        await pilot.pause()
        everything, traffic = shown(monitor, "all"), shown(monitor, "traffic")
        assert len(everything) == MAX_LINES and everything[0].endswith("line 10")
        assert len(traffic) == (MAX_LINES + 10) // 2  # Every TX line, under the bound
        assert traffic[-1].endswith(f"line {MAX_LINES + 8}")

    widget(scenario)


def test_switch_is_immediate_with_full_views():
    """Measured 2 to 3 ms with 5000 lines; rewriting them took 1.1 to 1.6 s. The bound leaves room for CI."""
    async def scenario(pilot, monitor):
        for index in range(MAX_LINES):
            monitor.add(line(("TX", "RX")[index % 2], f"line {index}", index))
        await pilot.pause()
        for view in ("traffic", "all", "traffic"):
            start = time.perf_counter()
            monitor.set_view(view)
            assert time.perf_counter() - start < 0.2
            await pilot.pause()

    widget(scenario)


# The application

def pytest_suite() -> suites.Suite:
    suite = suites.Suite("pytest", "pytest")
    suite.items.append(suites.Item("cases/test_fake.py::test_one", "", "cases/test_fake.py"))
    return suite


def drive(tmp_path, scenario, size=ui.SIZE):
    rig = ui.Rig()

    async def main():
        app = HilApp(rig.bench, ui.CATALOG, rig.session, run_factory=faults.fake_runs(tmp_path / "runs"),
                     discover=lambda *args, **kw: [pytest_suite(), RX])
        try:
            async with app.run_test(size=size) as pilot:
                await ui.until(pilot, app, State.CONNECTED)
                await pilot.press("ctrl+o")  # Tests tab
                await ui.settle(pilot, app)
                await ui.wait_for(pilot, lambda: app.tests.items, "the discovery")
                await scenario(pilot, app)
        finally:
            if app.session is not None:
                app.session.shutdown()

    asyncio.run(main())


def rx_events(item: suites.Item) -> list:
    """What core/runner.py sends for one T test traced by uart_rx_check.py."""
    nodeid = f"rx:{item.id}"
    logs = ["BAUD 9600", "TX  \\x00", "RX  [FE]", "BAUD 115200", "TX  RECOVERY_OK", "RX  RECOVERY_OK"]
    return ([{"event": "log", "logger": "hil.programmer", "level": "INFO", "text": "make uart-diag-flash"},
             {"event": "test_start", "nodeid": nodeid}]
            + [{"event": "log", "nodeid": nodeid, "logger": "hil.serial", "level": "INFO", "text": text}
               for text in logs]
            + [{"event": "report", "nodeid": nodeid, "hil_outcome": "PASS", "duration": 0.1},
               {"event": "test_end", "nodeid": nodeid}])


async def start(pilot, app, kind: str, selection: list) -> None:
    app.tests.post_message(tests_pane.TestsPane.Run(kind, selection, kind == "pytest"))
    await ui.wait_for(pilot, lambda: app.active_run is not None, "the run start")


async def send(pilot, app, events: list) -> None:
    for event in events:
        app.active_run.on_event({"t": time.time(), **event})
    await ui.wait_for(pilot, lambda: not app.run_events, "the events")
    await pilot.pause()


async def end_rx(pilot, app) -> None:
    app.active_run.finish()
    await ui.wait_for(pilot, lambda: app.active_run is None, "the run end")
    await ui.wait_for(pilot, lambda: isinstance(app.screen, ConfirmScreen) and app.screen.query("#no"),
                      "the question to flash hil-bench")
    await ui.settle(pilot, app)


def test_rx_run_shows_traffic_with_separators(tmp_path):
    item = RX.items[2]

    async def scenario(pilot, app):
        assert app.monitor.view == "all"
        await start(pilot, app, "rx_check", [item.id])
        assert app.monitor.view == "traffic"
        assert app.monitor.border_title.endswith("TX/RX only")
        await send(pilot, app, rx_events(item))
        traffic = shown(app.monitor, "traffic")
        at = traffic.index(f"── {item.id} {item.title} ──")
        assert [row.split()[1:3] for row in traffic[at + 1:]] == [["⇄", "BAUD"], ["→", "TX"], ["←", "RX"],
                                                                  ["⇄", "BAUD"], ["→", "TX"], ["←", "RX"]]
        assert traffic[at + 3].endswith("[FE]")
        assert not any("uart-diag-flash" in row for row in traffic)
        everything = shown(app.monitor, "all")
        assert any("programmer: make uart-diag-flash" in row for row in everything)
        assert any(row.split()[1:] == ["BAUD", "9600"] for row in everything)  # Typed, not "INFO serial: BAUD"
        assert not any("serial: BAUD" in row for row in everything)
        await end_rx(pilot, app)
        assert app.monitor.view == "traffic"  # Stays after the run

    drive(tmp_path, scenario)


def test_unknown_rx_id_gives_its_id_alone(tmp_path):
    async def scenario(pilot, app):
        await start(pilot, app, "rx_check", [RX.items[0].id])
        await send(pilot, app, [{"event": "test_start", "nodeid": "rx:FAKE_ID"}])
        assert "── FAKE_ID ──" in shown(app.monitor, "traffic")
        await end_rx(pilot, app)

    drive(tmp_path, scenario)


def test_pytest_run_brings_all_back_without_separator(tmp_path):
    async def scenario(pilot, app):
        app.monitor.set_view("traffic")
        await start(pilot, app, "pytest", [])
        assert app.monitor.view == "all"
        before = len(shown(app.monitor, "all"))
        await send(pilot, app, [{"event": "test_start", "nodeid": "cases/test_fake.py::test_one"},
                                {"event": "log", "logger": "hil.serial", "level": "INFO",
                                 "text": "TX  CMD id=1 command=HELLO"}])
        added = shown(app.monitor, "all")[before:]
        assert len(added) == 1 and added[0].split()[1:3] == ["TX", "CMD"]
        app.active_run.finish()
        await ui.wait_for(pilot, lambda: app.active_run is None, "the run end")
        await ui.until(pilot, app, State.CONNECTED)

    drive(tmp_path, scenario)


def test_scenario_brings_all_back(tmp_path):
    async def scenario(pilot, app):
        app.monitor.set_view("traffic")
        app._start_run(lambda on_event: faults.FakeRun("scenario", on_event, tmp_path / "scenario-run"),
                       "scenario", "Scenario: fake")
        await pilot.pause()
        assert app.monitor.view == "all"
        app.active_run.finish()
        await ui.wait_for(pilot, lambda: app.active_run is None, "the run end")
        await ui.settle(pilot, app)

    drive(tmp_path, scenario)


@pytest.mark.parametrize("key", ["f8", "ctrl+s"])
def test_key_switches_without_losing_a_line(tmp_path, key):
    item = RX.items[3]

    async def scenario(pilot, app):
        await start(pilot, app, "rx_check", [item.id])
        await send(pilot, app, rx_events(item))
        counts = (len(shown(app.monitor, "all")), len(shown(app.monitor, "traffic")))
        await pilot.press(key)
        await pilot.pause()
        assert app.monitor.view == "all"
        await pilot.press(key)
        await pilot.pause()
        assert app.monitor.view == "traffic"
        assert (len(shown(app.monitor, "all")), len(shown(app.monitor, "traffic"))) == counts
        await end_rx(pilot, app)

    drive(tmp_path, scenario)


def test_ctrl_s_from_a_field(tmp_path):
    """ctrl+s reaches the application from a field of the Commands tab (ctrl+u would not: Input uses it)."""
    async def scenario(pilot, app):
        await pilot.press("ctrl+o")  # Back to the Commands tab
        await ui.settle(pilot, app)
        await ui.select(pilot, app, "QSPI_READ")
        field = app.query_one("#arg-addr", Input)
        field.focus()
        field.value = "0x00FF0000"
        await pilot.pause()
        await pilot.press("ctrl+s")
        await pilot.pause()
        assert app.monitor.view == "traffic"
        assert field.value == "0x00FF0000"  # The field kept its text
        await pilot.press("f8")
        await pilot.pause()
        assert app.monitor.view == "all"

    drive(tmp_path, scenario)


def test_module_names_no_test():
    """The monitor gets the text of a separator from the application: it names no T id itself."""
    source = monitor_module.__file__
    ids = {item.id for item in RX.items}
    with open(source, encoding="utf-8") as handle:
        text = handle.read()
    assert not any(re.search(rf"\b{re.escape(test_id)}\b", text) for test_id in ids)
