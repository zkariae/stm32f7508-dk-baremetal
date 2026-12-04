"""Headless tests of the Purpose button, the key p and the Purpose window, on the fake firmware.

No board. The items come from the real UART RX plan (core/suites.py
discover_rx()) and the texts from the real rx_purposes.yaml, so no test id
or text is written here; a bad purposes file is written in tmp_path. The fake
bench and the fake runs are those of test_ui_commands and test_faults.

Checked: the window shows the id, title, Purpose, Checks and Expected of each
item as written ([FE] included), "Runs after" under an item that has after
entries, "no description" for an item without an entry and the error of a
bad file at the top; it closes with Escape, Enter or Close and fits 80
columns. The Tests pane keeps its five buttons in 80 columns (C5); Purpose is
active on the T1-T8 family and its tests only, during a run too, and p posts
nothing elsewhere. The application opens the window from p and from the
button, one at a time, shows a bad file there and goes on, and holds the run
events while the window is open.

Not tested here: the purposes file and its rules (test_purposes.py), the
monitor views (test_ui_traffic.py), a click at 80x24 (the monitor covers the
action row of the Tests tab there, as before phase K: p is checked instead),
and the glyphs in a real terminal, checked by eye on the board.

Version: 1.0
Date: 01/12/2026
Author: Z. BEN-AKKA
History:
  1.0  01/12/2026  Initial version.
"""

import asyncio
import io
import time

import pytest

pytest.importorskip("textual")

from rich.console import Console  # noqa: E402
from textual.app import App  # noqa: E402
from textual.containers import Vertical  # noqa: E402
from textual.widgets import Button  # noqa: E402

import test_faults as faults  # noqa: E402
import test_ui_commands as ui  # noqa: E402
from core import purposes, suites  # noqa: E402
from core.session import State  # noqa: E402
from ui import tests_pane  # noqa: E402  (the module: pytest would try to collect the class TestsPane)
from ui.app import ConfirmScreen, HilApp  # noqa: E402
from ui.purpose_screen import PurposeScreen  # noqa: E402

pytestmark = pytest.mark.ui

RX = suites.discover_rx()
REAL = purposes.load()
NARROW = (80, 24)
FAMILY_TITLE = tests_pane.FAMILY_TITLES["rx_check"]


def rx_item(index: int = 2) -> suites.Item:
    return RX.items[index]


def with_after() -> suites.Item:
    return next(item for item in RX.items if item.after)


def pytest_suite() -> suites.Suite:
    suite = suites.Suite("pytest", "pytest")
    suite.items += [suites.Item("cases/test_fake.py::test_one", "", "cases/test_fake.py"),
                    suites.Item("cases/test_fake.py::test_two", "", "cases/test_fake.py")]
    return suite


def plain(widget, width: int = 76) -> str:
    """Text of a Static as the terminal shows it, without styles."""
    out = io.StringIO()
    Console(file=out, width=width, color_system=None, legacy_windows=False).print(widget.content)
    return out.getvalue()


def flat(text: str) -> str:
    return " ".join(text.split())


# The window alone

class WindowHost(App):
    def __init__(self):
        super().__init__()
        self.results = []

    def done(self, value):
        self.results.append(value)


def window(scenario, *args, size=NARROW):
    async def main():
        app = WindowHost()
        async with app.run_test(size=size) as pilot:
            screen = PurposeScreen(*args)
            app.push_screen(screen, app.done)
            await pilot.pause()
            await scenario(pilot, app, screen)

    asyncio.run(main())


def test_window_one_test():
    item = rx_item()
    entry = REAL.get(item.id)

    async def scenario(pilot, app, screen):
        assert plain(screen.query_one("#heading")).strip() == f"{item.id}  {item.title}"
        text = plain(screen.query_one("#entry-0"))
        assert item.id in text and item.title in text
        for label, value in (("Purpose", entry.purpose), ("Checks", entry.checks), ("Expected", entry.expected)):
            assert label in text
            assert flat(value) in flat(text)
        assert not screen.query("#file-error")

    window(scenario, f"{item.id}  {item.title}", [item], REAL)


def test_window_shows_brackets_as_written():
    """A received byte such as [FE] is text, never markup."""
    item = suites.Item("FAKE", "Fake", "uart_rx")
    fake = purposes.Purposes([purposes.Purpose("FAKE", "[bold]not bold[/bold]", "[FE] then [ORE]", "[EMPTY n=32]")])

    async def scenario(pilot, app, screen):
        text = flat(plain(screen.query_one("#entry-0")))
        for value in ("[bold]not bold[/bold]", "[FE] then [ORE]", "[EMPTY n=32]"):
            assert value in text

    window(scenario, "Fake", [item], fake)


def test_window_family_lists_all():
    later = with_after()

    async def scenario(pilot, app, screen):
        entries = list(screen.query(".entry"))
        assert len(entries) == len(RX.items)
        for item, widget in zip(RX.items, entries):
            text = plain(widget)
            assert text.split()[0] == item.id  # Plan order
            runs_after = "Runs after " + " ".join(item.after)
            assert (runs_after in flat(text)) == bool(item.after)
        assert "Runs after " + " ".join(later.after) in flat(plain(entries[RX.items.index(later)]))

    window(scenario, FAMILY_TITLE, RX.items, REAL)


def test_window_missing_entry():
    item = suites.Item("FAKE_ID", "Not described", "uart_rx")

    async def scenario(pilot, app, screen):
        text = plain(screen.query_one("#entry-0"))
        assert "no description in rx_purposes.yaml" in text
        assert "Purpose" not in text

    window(scenario, "Fake", [item], REAL)


def test_window_file_error():
    async def scenario(pilot, app, screen):
        assert "rx_purposes.yaml: broken" in plain(screen.query_one("#file-error"))
        assert all("no description" in plain(widget) for widget in screen.query(".entry"))

    window(scenario, FAMILY_TITLE, RX.items[:2], purposes.empty(), "rx_purposes.yaml: broken")


@pytest.mark.parametrize("close", ["escape", "enter", "#close"])
def test_window_closes(close):
    async def scenario(pilot, app, screen):
        if close.startswith("#"):
            await pilot.click(close)
        else:
            await pilot.press(close)
        await pilot.pause()
        assert app.results == [None]
        assert app.screen is not screen

    window(scenario, FAMILY_TITLE, RX.items, REAL)


def test_window_fits_80_columns_and_scrolls():
    async def scenario(pilot, app, screen):
        box = screen.query_one(Vertical)
        assert box.region.x >= 0 and box.region.right <= NARROW[0]
        for widget in screen.query(".entry"):
            width = widget.content_region.width
            assert max(len(line) for line in plain(widget, width).splitlines()) <= width
        entries = screen.query_one("#entries")
        before = entries.scroll_y
        await pilot.press("down", "down", "down")
        await pilot.pause()
        assert entries.scroll_y > before

    window(scenario, FAMILY_TITLE, RX.items, REAL)


# The Tests pane alone

class PaneHost(App):
    def __init__(self):
        super().__init__()
        self.asked = []

    def compose(self):
        yield tests_pane.TestsPane()

    def on_tests_pane_purpose(self, message):
        self.asked.append((message.heading, [item.id for item in message.items]))


def pane(scenario, size=NARROW):
    async def main():
        app = PaneHost()
        async with app.run_test(size=size) as pilot:
            app.query_one(tests_pane.TestsPane).set_suites([pytest_suite(), RX])
            await pilot.pause()
            await scenario(pilot, app, app.query_one(tests_pane.TestsPane))

    asyncio.run(main())


def find(tree, level: str, kind: str, value=None):
    stack = list(tree.root.children)
    while stack:
        node = stack.pop(0)
        if node.data is not None and node.data[0] == level and node.data[1] == kind and \
                (value is None or node.data[2] == value):
            return node
        stack += list(node.children)
    raise AssertionError(f"no node {level} {kind} {value}")


async def cursor(pilot, pane_widget, level: str, kind: str, value=None):
    tree = pane_widget.query_one("#tree")
    tree.move_cursor(find(tree, level, kind, value))
    tree.focus()
    await pilot.pause()
    return tree


def test_five_buttons_fit_80_columns():
    """C5: the Purpose button is reachable at 80 columns, its four neighbours too."""
    async def scenario(pilot, app, pane_widget):
        actions = pane_widget.query_one("#actions")
        buttons = list(pane_widget.query("#actions Button"))
        assert [button.id for button in buttons] == ["run", "stop", "options", "purpose", "refresh"]
        for button in buttons:
            assert actions.region.x <= button.region.x and button.region.right <= actions.region.right
            assert button.region.y == buttons[0].region.y
            assert button.region.width >= len(str(button.label))
        for left, right in zip(buttons, buttons[1:]):
            assert left.region.right <= right.region.x

    pane(scenario)


NODES = {
    "pytest-file": ("group", "pytest", "cases/test_fake.py", False),
    "pytest-test": ("item", "pytest", "cases/test_fake.py::test_one", False),
    "rx-family": ("family", "rx_check", None, True),
    "rx-test": ("item", "rx_check", None, True),
}


@pytest.mark.parametrize("level, kind, value, active", NODES.values(), ids=NODES.keys())
def test_button_follows_the_cursor(level, kind, value, active):
    if level == "item" and kind == "rx_check":
        value = with_after().id

    async def scenario(pilot, app, pane_widget):
        await cursor(pilot, pane_widget, level, kind, value)
        assert pane_widget.query_one("#purpose", Button).disabled is not active
        await pilot.press("p")
        await pilot.pause()
        if not active:
            assert app.asked == []
        elif level == "family":
            assert app.asked == [(FAMILY_TITLE, [item.id for item in RX.items])]
        else:
            later = with_after()
            assert app.asked == [(f"{later.id}  {later.title}", [later.id])]

    pane(scenario)


def test_button_active_during_a_run():
    async def scenario(pilot, app, pane_widget):
        await cursor(pilot, pane_widget, "item", "rx_check", rx_item().id)
        pane_widget.set_running(True)
        await pilot.pause()
        assert not pane_widget.query_one("#purpose", Button).disabled
        await pilot.click("#purpose")
        await pilot.pause()
        assert app.asked == [(f"{rx_item().id}  {rx_item().title}", [rx_item().id])]

    pane(scenario, size=ui.SIZE)


# The application

def drive(tmp_path, scenario, size=ui.SIZE, purposes_file=None):
    rig = ui.Rig()
    kwargs = {"purposes_file": purposes_file} if purposes_file is not None else {}

    async def main():
        app = HilApp(rig.bench, ui.CATALOG, rig.session, run_factory=faults.fake_runs(tmp_path / "runs"),
                     discover=lambda *args, **kw: [pytest_suite(), RX], **kwargs)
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


async def opened(pilot, app) -> PurposeScreen:
    await ui.wait_for(pilot, lambda: isinstance(app.screen, PurposeScreen), "the Purpose window")
    await pilot.pause()
    return app.screen


async def closed(pilot, app) -> None:
    await pilot.press("escape")
    await ui.wait_for(pilot, lambda: not isinstance(app.screen, PurposeScreen), "the window to close")
    await pilot.pause()


def test_key_p_on_the_family(tmp_path):
    async def scenario(pilot, app):
        await cursor(pilot, app.tests, "family", "rx_check")
        await pilot.press("p")
        screen = await opened(pilot, app)
        assert screen.heading == FAMILY_TITLE
        assert [item.id for item in screen.items] == [item.id for item in RX.items]
        assert screen.error == ""
        await closed(pilot, app)

    drive(tmp_path, scenario)


def test_button_on_a_test(tmp_path):
    item = rx_item()

    async def scenario(pilot, app):
        await cursor(pilot, app.tests, "item", "rx_check", item.id)
        await pilot.click("#purpose")
        screen = await opened(pilot, app)
        assert screen.heading == f"{item.id}  {item.title}"
        assert [entry.id for entry in screen.items] == [item.id]
        assert REAL.get(item.id).purpose in flat(plain(screen.query_one("#entry-0")))
        await closed(pilot, app)

    drive(tmp_path, scenario)


def test_key_p_at_80x24(tmp_path):
    """C5 at the smallest size: the key works where the monitor covers the button row."""
    item = rx_item(4)

    async def scenario(pilot, app):
        await cursor(pilot, app.tests, "item", "rx_check", item.id)
        await pilot.press("p")
        screen = await opened(pilot, app)
        assert screen.heading == f"{item.id}  {item.title}"
        box = screen.query_one(Vertical)
        assert box.region.right <= NARROW[0]
        await closed(pilot, app)

    drive(tmp_path, scenario, size=NARROW)


def test_bad_purposes_file_is_shown(tmp_path):
    bad = tmp_path / "rx_purposes.yaml"
    bad.write_text("schema_version: 2\ntests: {}\n", encoding="utf-8")

    async def scenario(pilot, app):
        assert "schema_version must be 1" in app.purposes_error
        await cursor(pilot, app.tests, "item", "rx_check", rx_item().id)
        await pilot.click("#purpose")
        screen = await opened(pilot, app)
        assert "schema_version must be 1" in plain(screen.query_one("#file-error"))
        assert "no description" in plain(screen.query_one("#entry-0"))
        await closed(pilot, app)
        assert app.session.state is State.CONNECTED  # The TUI goes on

    drive(tmp_path, scenario, purposes_file=bad)


def test_one_window_at_a_time(tmp_path):
    async def scenario(pilot, app):
        await cursor(pilot, app.tests, "family", "rx_check")
        await pilot.press("p")
        await opened(pilot, app)
        app.tests.post_message(tests_pane.TestsPane.Purpose("again", RX.items[:1]))
        await pilot.pause()
        assert sum(isinstance(screen, PurposeScreen) for screen in app.screen_stack) == 1
        await closed(pilot, app)
        assert not any(isinstance(screen, PurposeScreen) for screen in app.screen_stack)

    drive(tmp_path, scenario)


def test_run_events_wait_under_the_window(tmp_path):
    item = rx_item()
    lines = ["TX  RECOVERY_OK", "RX  RECOVERY_OK"]

    async def scenario(pilot, app):
        app.tests.post_message(tests_pane.TestsPane.Run("rx_check", [item.id], False))
        await ui.wait_for(pilot, lambda: app.active_run is not None, "the run start")
        await cursor(pilot, app.tests, "item", "rx_check", item.id)
        await pilot.click("#purpose")
        await opened(pilot, app)
        shown = len(app.monitor.logs["all"].lines)
        events = [{"t": time.time(), "event": "test_start", "nodeid": f"rx:{item.id}"}]
        events += [{"t": time.time(), "event": "log", "nodeid": f"rx:{item.id}", "logger": "hil.serial",
                    "level": "INFO", "text": text} for text in lines]
        for event in events:
            app.active_run.on_event(event)
        await asyncio.sleep(0.3)  # Several refresh periods
        await pilot.pause()
        assert len(app.run_events) == len(events)  # Held while the window is open
        assert len(app.monitor.logs["all"].lines) == shown
        await closed(pilot, app)
        await ui.wait_for(pilot, lambda: not app.run_events, "the events after the window")
        await pilot.pause()
        assert len(app.monitor.logs["all"].lines) == shown + len(events)  # Separator, TX and RX
        app.active_run.finish()
        await ui.wait_for(pilot, lambda: app.active_run is None, "the run end")
        await ui.wait_for(pilot, lambda: isinstance(app.screen, ConfirmScreen) and app.screen.query("#no"),
                          "the question to flash hil-bench")
        await ui.settle(pilot, app)

    drive(tmp_path, scenario)
