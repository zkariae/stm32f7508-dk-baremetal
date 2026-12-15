"""Headless tests of the TUI home screen on the fake firmware (C1, C6).

No board. HilApp runs with App.run_test() and its real Session thread, on
the FakePort of tests/host/hil/unit/hil_fake.py and a fake programmer whose
reset queues a banner. The fake firmware answers HELLO and CAPS like
hil-bench and every other command with status=OK and its arguments echoed;
a value "bad" gets ERR INVALID_ARGUMENT, so a rejected case goes through the
real result view. The tests are synchronous and drive the pilot with
asyncio.run, so no async pytest plugin is needed. The fake firmware answers
at once, so its timeouts are only margins: wide enough that a loaded CI host
which pauses the session thread does not take a ready answer for a timeout.

Checked: the list follows CAPS and the catalogue, keys and Free form
changes faster than a form build leave one form, the latest, each catalogue command is
sent from its form with its default arguments, a typed error sends nothing,
the free form sends a rejected value, a text field is typed in ASCII and sent
in hexadecimal with its spaces, from both forms, each color field lists
the colours of colors.yaml with its default picked, a picked or typed name
is sent as its value, a typed 0x value wins, the blank line sends no
colour, a read hex data field and each DATA record of a dump are shown as
text (eight records at most), the confirmation of a
command with an effect, Send only in a session, a timeout and an unexpected reset lose the
session and Recover brings it back, a busy port names its holder, the keys
work from a field, Quit frees the port, and hil_tui.py stops on a bad bench
or catalogue.

Not tested here: the real port and board (E16), the CMake targets, and the
rendering in a real terminal (the VS Code key capture was checked by hand).

Version: 1.8
Date: 15/12/2026
Author: Z. BEN-AKKA
History:
  1.0  09/11/2026  Initial version.
  1.1  13/11/2026  Wider timeouts of the fake bench and a longer wait: a loaded CI host missed the 0.3 s answer.
  1.2  16/11/2026  CAPS pages limited by the 128 byte line, as hil-bench: 8 names and next=16 passed it.
  1.3  25/11/2026  Add the text field tests.
  1.4  26/11/2026  Add the colour list tests.
  1.5  01/12/2026  Fake firmware at protocol 2.0.
  1.6  03/12/2026  Docstring: the targets are CMake targets.
  1.7  14/12/2026  Fast keys and Free form changes during a form build leave the latest form.
  1.8  15/12/2026  Hex data and DATA records shown as text; fake flash for QSPI_READ and QSPI_DUMP.
"""

import asyncio
import copy
import zlib

import pytest
import yaml

pytest.importorskip("textual")

from textual.widgets import Button, Checkbox, Input, OptionList, Select, Static  # noqa: E402

import hil_tui  # noqa: E402
from adapters.serial_adapter import PortBusy, SerialAdapter  # noqa: E402
from core.catalog import DEFAULT_COLORS, default_text, load  # noqa: E402
from core.session import Session, State, load_bench  # noqa: E402
from ui.app import ConfirmScreen, HilApp  # noqa: E402
from ui.commands_pane import RECORDS_SHOWN, hex_text  # noqa: E402
from ui.monitor import Monitor  # noqa: E402
from unit.hil_fake import FakePort  # noqa: E402

pytestmark = pytest.mark.ui

CATALOG = load()
NAMES = CATALOG.names()
BANNER = b"READY name=hil-bench fw=2.0.0 proto=2.0 build=abc1234 reset=PIN reset_flags=0x04000000\r\n"
SW_BANNER = BANNER.replace(b"reset=PIN reset_flags=0x04000000", b"reset=SW reset_flags=0x14000000")
CAPS_PAGE = 8  # Names per CAPS page at most; the line length decides first, as in hil-bench
LINE_MAX_LEN = 128  # Bytes of a line without its terminator (tests/protocol.md section 2.2)
HOLDER = "python3 -m serial.tools.miniterm (PID 42)"
SIZE = (120, 36)
WAIT = 6.0  # Seconds a test waits for a state, well above the response timeout
STEP = 0.05


# Fake bench

class Port(FakePort):
    """FakePort that remembers whether it was closed."""

    def __init__(self, responder):
        super().__init__(responder)
        self.closed = False

    def close(self) -> None:
        self.closed = True


class Programmer:
    """Fake programmer: reset() queues the banner the board would send."""

    def __init__(self, port: Port):
        self.port = port

    def reset(self) -> None:
        self.port.incoming += BANNER

    def build_id(self) -> str:
        return "abc1234"


class Rig:
    """The fake bench behind one HilApp: firmware, port, programmer and port lock."""

    def __init__(self, caps: list = NAMES):
        self.bench = copy.deepcopy(load_bench())
        self.bench["delays"]["port_open_settle"] = 0.0
        self.bench["timeouts"]["startup"] = 2.0  # Margins only: the fake answers at once
        self.bench["timeouts"]["response"] = 1.0
        self.caps = caps
        self.silent = False  # The firmware stops answering
        self.holder = None  # Program that holds the port, or None
        self.flash = {}  # Address: byte of the fake QSPI flash; 0xFF elsewhere, as erased
        self.port = Port(self.respond)

    def store(self, addr: int, data: bytes) -> None:
        for offset, byte in enumerate(data):
            self.flash[addr + offset] = byte

    def read(self, addr: int, length: int) -> bytes:
        return bytes(self.flash.get(addr + offset, 0xFF) for offset in range(length))

    def respond(self, line: str) -> bytes:
        if self.silent:
            return b""
        tokens = dict(token.split("=", 1) for token in line.split()[1:])
        request_id, command = tokens.pop("id"), tokens.pop("command")
        records = ""
        if command == "HELLO":
            body = "status=OK name=hil-bench proto=2.0 fw=2.0.0 build=abc1234"
        elif command == "CAPS":
            body = self.caps_page(request_id, int(tokens.get("start", "0")))
        elif "bad" in tokens.values():
            body = "status=ERR code=INVALID_ARGUMENT"
        else:  # The arguments echoed, then the read data of QSPI_READ and QSPI_DUMP from the fake flash
            body = " ".join(["status=OK"] + [f"{key}={value}" for key, value in tokens.items()])
            if command in ("QSPI_READ", "QSPI_DUMP"):
                addr, length = int(tokens["addr"], 16), int(tokens["len"])
                data = self.read(addr, length)
                if command == "QSPI_READ":
                    body += f" data={data.hex().upper()}"
                else:  # DATA lines of 32 bytes before the RESULT (tests/protocol.md section 6.27)
                    records = "".join(f"DATA id={request_id} addr=0x{addr + start:08X} "
                                      f"data={data[start:start + 32].hex().upper()}\r\n"
                                      for start in range(0, length, 32))
                    body += f" crc32=0x{zlib.crc32(data):08X}"
        return f"{records}RESULT id={request_id} {body}\r\nEND id={request_id}\r\n".encode()

    def caps_page(self, request_id: str, start: int) -> str:
        """Whole names while the line, next included, stays within LINE_MAX_LEN (commands.c Caps)."""
        total = len(self.caps)
        head = f"RESULT id={request_id} status=OK total={total} start={start} names="
        end = start + 1  # One name at least, as hil-bench
        while end < total and end - start < CAPS_PAGE:
            tail = f" next={end + 1}" if end + 1 < total else ""
            if len(head + ",".join(self.caps[start:end + 1]) + tail) > LINE_MAX_LEN:
                break
            end += 1
        body = f"status=OK total={total} start={start} names={','.join(self.caps[start:end])}"
        return body + (f" next={end}" if end < total else "")

    def open(self, serial_config, timeout, name):
        if self.holder is not None:
            raise PortBusy(name, self.holder)
        self.port.closed = False
        return SerialAdapter(self.port, timeout)

    def session(self, bench, on_event, port=None) -> Session:
        return Session(bench, on_event, port=port, open_port=self.open, programmer=Programmer(self.port))

    def requests(self) -> list:
        """Requests written after HELLO and CAPS, without their id."""
        lines = [line.split(" ", 2)[2] for line in self.port.written if line.startswith("CMD ")]
        return [line for line in lines if line != "command=HELLO" and not line.startswith("command=CAPS ")]


def drive(rig: Rig, scenario, connected: bool = True, catalog=CATALOG) -> HilApp:
    """Run the application on the rig, wait for the session, then play the scenario."""

    async def main():
        app = HilApp(rig.bench, catalog, rig.session)
        try:
            async with app.run_test(size=SIZE) as pilot:
                if connected:
                    await until(pilot, app, State.CONNECTED)
                await scenario(pilot, app)
        finally:
            if app.session is not None:
                app.session.shutdown()  # Idempotent: the thread may already be gone
        return app

    return asyncio.run(main())


async def wait_for(pilot, condition, what: str) -> None:
    """Poll the UI until condition() holds; conditions, not fixed delays, keep a loaded CI stable."""
    for _ in range(int(WAIT / STEP)):
        if condition():
            return
        await pilot.pause(STEP)
    pytest.fail(f"timed out waiting for {what}")


async def until(pilot, app: HilApp, state: State) -> None:
    """The session reached state and the UI shows it (the badge is written by the event handler)."""
    await wait_for(pilot, lambda: app.session.state is state and f" {state.value} " in text(app, "#status"),
                   f"state {state.value}")
    await settle(pilot, app)


async def settle(pilot, app: HilApp) -> None:
    """Let the messages run and the form worker finish (CAPS highlights a command, then builds its form)."""
    await pilot.pause()
    await app.workers.wait_for_complete()
    await pilot.pause()


async def select(pilot, app: HilApp, name: str) -> None:
    commands = app.query_one("#commands", OptionList)
    commands.highlighted = commands.get_option_index(name)
    await settle(pilot, app)


async def send(pilot, confirm: bool | None = None) -> None:
    """Press Send, answer the confirmation when one is expected, wait for the answer if sent."""
    app = pilot.app
    await pilot.click("#send")
    await pilot.pause()
    if confirm is not None:
        await wait_for(pilot, lambda: isinstance(app.screen, ConfirmScreen), "the confirmation")
        await pilot.click("#yes" if confirm else "#no")
        await pilot.pause()
    await wait_for(pilot, lambda: app.pending is None, "the answer")
    await pilot.pause()


def text(app: HilApp, selector: str) -> str:
    return str(app.query_one(selector, Static).render())


# List

def test_list_follows_caps_and_catalogue():
    rig = Rig(caps=[name for name in NAMES if name != "LCD_PIXEL"] + ["SELF_TEST"])

    async def scenario(pilot, app):
        commands = app.query_one("#commands", OptionList)
        for name in NAMES + ["SELF_TEST"]:
            commands.get_option(name)  # Raises if missing
        assert commands.get_option("LCD_PIXEL").disabled
        assert not commands.get_option("LED_SET").disabled
        assert "free" in str(commands.get_option("SELF_TEST").prompt)
        assert "not in this firmware" in str(commands.get_option("LCD_PIXEL").prompt)

    drive(rig, scenario)


KEY_GAPS = (0.0, 0.005, 0.01, 0.02, 0.04)  # Seconds between keys: some land while a form is being built


FORM_ID_PREFIXES = ("arg-", "pick-", "err-", "free-line")  # Ids the pane gives; a Select has inner ids of its own


def form_ids(app: HilApp) -> list:
    """Ids the pane gave to the widgets of the form, repeats included."""
    return [widget.id for widget in app.query_one("#form").query("*")
            if widget.id is not None and widget.id.startswith(FORM_ID_PREFIXES)]


def form_titles(app: HilApp) -> list:
    """Title lines in the form: one per built form, "NAME  summary  (protocol.md x.y)"."""
    return [str(widget.render()) for widget in app.query_one("#form").query(Static)
            if "(protocol.md" in str(widget.render())]


async def check_last_form(pilot, app: HilApp) -> None:
    """The application still runs and shows one form, the one of the highlighted command."""
    await settle(pilot, app)
    assert app.is_running
    commands = app.query_one("#commands", OptionList)
    name = commands.get_option_at_index(commands.highlighted).id
    titles = form_titles(app)
    assert len(titles) == 1 and titles[0].startswith(f"{name}  ")
    ids = form_ids(app)
    assert len(ids) == len(set(ids))


def test_fast_keys_build_the_last_form():
    """Keys faster than a form build: the form of the last highlighted command, and the app still runs."""
    rig = Rig()

    async def scenario(pilot, app):
        commands = app.query_one("#commands", OptionList)
        # The key actions themselves: pilot.press waits until the app is idle, so a build would end first
        moves = [commands.action_cursor_down] * 8 + [commands.action_cursor_up] * 3
        for move in moves:
            for gap in KEY_GAPS:
                move()
                await asyncio.sleep(gap)
        await check_last_form(pilot, app)

    drive(rig, scenario)


def test_free_form_toggled_during_a_build():
    """Free form ticked and unticked while the form is being built: one form, typed fields at the end."""
    rig = Rig()

    async def scenario(pilot, app):
        await select(pilot, app, "LCD_TEXT")
        free = app.query_one("#free", Checkbox)
        for gap in KEY_GAPS * 2:
            free.value = not free.value
            await asyncio.sleep(gap)
        free.value = False
        await check_last_form(pilot, app)
        assert not app.query("#free-line")

    drive(rig, scenario)


# Send

@pytest.mark.parametrize("name", NAMES)
def test_send_with_defaults(name):
    """Each catalogue command goes out from its form with its default arguments."""
    rig = Rig()
    command = CATALOG.commands[name]
    expected = CATALOG.check(name, {arg.name: default_text(arg) for arg in command.args if default_text(arg)})

    async def scenario(pilot, app):
        await select(pilot, app, name)
        await send(pilot, confirm=True if command.needs_confirmation else None)
        line = " ".join([f"command={name}"] + [f"{key}={value}" for key, value in expected.items()])
        assert rig.port.written[-1].endswith(line)
        result = text(app, "#result")
        assert name in result and "status" in result and "OK" in result
        for key, value in expected.items():
            assert key in result and value in result

    drive(rig, scenario)


def test_typed_error_sends_nothing():
    rig = Rig()

    async def scenario(pilot, app):
        await select(pilot, app, "QSPI_READ")
        app.query_one("#arg-addr", Input).value = "00FF0000"  # No 0x prefix
        written = len(rig.port.written)
        await send(pilot)
        assert len(rig.port.written) == written
        assert "addr:" in text(app, "#err-addr")
        assert "Not sent" in text(app, "#form-error")

    drive(rig, scenario)


def test_free_form_sends_a_rejected_value():
    """C1 rejected case: the free form sends the value as typed, the ERR is shown."""
    rig = Rig()

    async def scenario(pilot, app):
        await select(pilot, app, "LED_SET")
        app.query_one("#free", Checkbox).value = True
        await settle(pilot, app)
        app.query_one("#free-line", Input).value = "state=bad"
        await send(pilot)
        assert rig.requests()[-1] == "command=LED_SET state=bad"
        result = text(app, "#result")
        assert "ERR" in result and "INVALID_ARGUMENT" in result

    drive(rig, scenario)


# Read data shown as text

MESSAGE = (b"Hello everyone, as you see here I wrote this text in the test area of the QSPI flash of the "
           b"STM32F7508-DK board, 32 bytes per request from the HIL bench TUI, then read it back.")
TEST_AREA = 0x00FF0000


@pytest.mark.parametrize("value, shown", [
    ("48656C6C6F", "Hello"),
    ("48656c6c6f", "Hello"),
    ("FF0A41207E", "..A ~"),
    ("", None),
    ("486", None),
    ("ZZ", None),
], ids=["upper", "lower", "not_printable", "empty", "odd_digits", "not_hex"])
def test_hex_text(value, shown):
    assert hex_text(value) == shown


async def read_with(pilot, app: HilApp, name: str, length: int) -> str:
    """Send a read of the test area from the typed form; the result text."""
    await select(pilot, app, name)
    app.query_one("#arg-addr", Input).value = f"0x{TEST_AREA:08X}"
    app.query_one("#arg-len", Input).value = str(length)
    await send(pilot)
    return text(app, "#result")


def test_read_shows_its_text():
    """QSPI_READ: a text row below the data field, a dot for each erased byte."""
    rig = Rig()
    rig.store(TEST_AREA, b"Hello")

    async def scenario(pilot, app):
        result = await read_with(pilot, app, "QSPI_READ", 8)
        assert "48656C6C6FFFFFFF" in result
        assert '"Hello..."' in result

    drive(rig, scenario)


def test_dump_shows_the_text_of_each_data_line():
    """QSPI_DUMP of the 176 byte message: 6 DATA lines, each with its address and text."""
    rig = Rig()
    rig.store(TEST_AREA, MESSAGE)

    async def scenario(pilot, app):
        result = await read_with(pilot, app, "QSPI_DUMP", len(MESSAGE))
        assert f"0x{zlib.crc32(MESSAGE):08X}" in result
        for start in range(0, len(MESSAGE), 32):
            assert f"0x{TEST_AREA + start:08X}  {MESSAGE[start:start + 32].decode()}" in result
        assert "more DATA lines" not in result

    drive(rig, scenario)


def test_dump_shows_at_most_some_data_lines():
    """QSPI_DUMP of 4096 bytes: 128 DATA lines, the first ones shown, then how many more."""
    rig = Rig()
    rig.bench["timeouts"]["response"] = 5.0  # Margin: pytest logs each of the 130 lines read

    async def scenario(pilot, app):
        result = await read_with(pilot, app, "QSPI_DUMP", 4096)
        assert f"0x{TEST_AREA + 32 * (RECORDS_SHOWN - 1):08X}" in result
        assert f"0x{TEST_AREA + 32 * RECORDS_SHOWN:08X}" not in result
        assert f"{128 - RECORDS_SHOWN} more DATA lines" in result

    drive(rig, scenario)


# Text field: typed in ASCII, sent in hexadecimal

TEXT_CATALOGUE = """\
schema_version: 1
commands:
  CMD:
    group: G
    summary: s
    spec: "6.1"
    args:
      x: {type: int, min: 0, max: 9, default: 3}
      n: {type: text, bytes: [1, 20], default: "Hello"}
  OTHER:
    group: G
    summary: s
    spec: "6.1"
    args: {}
"""


@pytest.fixture
def play_text(tmp_path):
    """Play scenario(rig, pilot, app) on the form of CMD, from a catalogue with a text argument."""
    path = tmp_path / "commands.yaml"
    path.write_text(TEXT_CATALOGUE, encoding="utf-8")
    rig = Rig(caps=["HELLO", "CAPS", "CMD", "OTHER"])

    def play(scenario):
        async def on_form(pilot, app):
            await select(pilot, app, "CMD")
            await scenario(rig, pilot, app)

        drive(rig, on_form, catalog=load(path))

    return play


async def check_free(pilot, app: HilApp) -> None:
    app.query_one("#free", Checkbox).value = True
    await settle(pilot, app)


def test_text_field_shows_ascii(play_text):
    async def scenario(rig, pilot, app):
        field = app.query_one("#arg-n", Input)
        assert field.value == "Hello"
        assert field.placeholder == "1 to 20 ASCII characters"

    play_text(scenario)


@pytest.mark.parametrize("typed, sent", [
    ("Hello world", "48656C6C6F20776F726C64"),
    (" x ", "207820"),
    ("   ", "202020"),
], ids=["two_words", "outer_spaces", "spaces_only"])
def test_text_field_is_sent_in_hexadecimal(play_text, typed, sent):
    async def scenario(rig, pilot, app):
        app.query_one("#arg-n", Input).value = typed
        await send(pilot)
        assert rig.requests() == [f"command=CMD x=3 n={sent}"]

    play_text(scenario)


def test_text_error_sends_nothing(play_text):
    async def scenario(rig, pilot, app):
        app.query_one("#arg-n", Input).value = "é"
        await send(pilot)
        assert rig.requests() == []
        assert text(app, "#err-n") == "n: printable ASCII characters only"

    play_text(scenario)


@pytest.mark.parametrize("typed, sent", [
    ("Hello world", "48656C6C6F20776F726C64"),
    (" x ", "207820"),
    ("é", "C3A9"),
], ids=["two_words", "outer_spaces", "rejected_by_the_typed_form"])
def test_free_form_shows_typed_text_in_hexadecimal(play_text, typed, sent):
    async def scenario(rig, pilot, app):
        app.query_one("#arg-n", Input).value = typed
        await check_free(pilot, app)
        assert app.query_one("#free-line", Input).value == f"x=3 n={sent}"
        await send(pilot)
        assert rig.requests() == [f"command=CMD x=3 n={sent}"]

    play_text(scenario)


def test_free_form_shows_default_text_in_hexadecimal(play_text):
    """Free form chosen before the command: the line starts from the defaults."""

    async def scenario(rig, pilot, app):
        await select(pilot, app, "OTHER")
        await check_free(pilot, app)
        await select(pilot, app, "CMD")
        assert app.query_one("#free-line", Input).value == "x=3 n=48656C6C6F"

    play_text(scenario)


# Colour fields: a list of colors.yaml beside a 0x field

COLOURS = yaml.safe_load(DEFAULT_COLORS.read_text(encoding="utf-8"))["colors"]  # Read here, not through catalog.py
COLOUR_ARGS = [(name, arg.name) for name in NAMES for arg in CATALOG.commands[name].args if arg.type == "color"]

COLOUR_CATALOGUE = """\
schema_version: 1
commands:
  CMD:
    group: G
    summary: s
    spec: "6.1"
    args:
      color: {type: color, default: 0x1234}
"""


def value_of(name: str) -> str:
    return COLOURS[name]["rgb565"]


def options(pick: Select) -> list:
    """(prompt, value) of the list, the blank line left out."""
    return [(str(prompt), value) for prompt, value in pick._options if value is not Select.NULL]


def test_colour_arguments_of_the_catalogue():
    """The parametrized test below covers every color argument, so a new one is not left out silently."""
    assert COLOUR_ARGS == [("LCD_FILL", "color"), ("LCD_CIRCLE", "color"), ("LCD_LINE", "color"),
                           ("LCD_TEXT", "color"), ("LCD_TEXT", "bg"), ("TOUCH_DRAW", "color")]


@pytest.mark.parametrize("name, arg", COLOUR_ARGS, ids=[f"{name}_{arg}" for name, arg in COLOUR_ARGS])
def test_colour_list_in_every_colour_field(name, arg):
    rig = Rig()

    async def scenario(pilot, app):
        await select(pilot, app, name)
        pick = app.query_one(f"#pick-{arg}", Select)
        assert options(pick) == [(", ".join([colour, *entry["aliases"]]), colour) for colour, entry in COLOURS.items()]
        assert any(value is Select.NULL for _, value in pick._options)  # The blank line: no colour
        assert app.query_one(f"#arg-{arg}", Input).placeholder.startswith("or 0x and 1 to 4 hex digits")

    drive(rig, scenario)


def test_colour_default_is_preselected():
    rig = Rig()
    seen = {}

    async def scenario(pilot, app):
        for name, arg in [("LCD_FILL", "color"), ("LCD_TEXT", "color"), ("LCD_TEXT", "bg")]:
            await select(pilot, app, name)
            seen[name, arg] = (app.query_one(f"#pick-{arg}", Select).value, app.query_one(f"#arg-{arg}", Input).value)

    drive(rig, scenario)
    assert seen == {("LCD_FILL", "color"): ("black", ""), ("LCD_TEXT", "color"): ("white", ""),
                    ("LCD_TEXT", "bg"): ("black", "")}


def test_unlisted_default_stays_typed(tmp_path):
    """A default that is not in colors.yaml: nothing picked, the value in the 0x field, sent as is."""
    path = tmp_path / "commands.yaml"
    path.write_text(COLOUR_CATALOGUE, encoding="utf-8")
    rig = Rig(caps=["HELLO", "CAPS", "CMD"])

    async def scenario(pilot, app):
        await select(pilot, app, "CMD")
        assert app.query_one("#pick-color", Select).value is Select.NULL
        assert app.query_one("#arg-color", Input).value == "0x1234"
        await send(pilot)
        assert rig.requests() == ["command=CMD color=0x1234"]

    drive(rig, scenario, catalog=load(path))


async def pick(pilot, arg: str, colour) -> None:
    pilot.app.query_one(f"#pick-{arg}", Select).value = colour
    await pilot.pause()


@pytest.mark.parametrize("colour", ["red", "orange", "grey"])
def test_picked_colour_is_sent_as_its_value(colour):
    rig = Rig()

    async def scenario(pilot, app):
        await select(pilot, app, "LCD_FILL")
        await pick(pilot, "color", colour)
        await send(pilot)
        assert rig.requests() == [f"command=LCD_FILL color={value_of(colour)}"]

    drive(rig, scenario)


def test_typed_hex_wins_over_the_list():
    rig = Rig()

    async def scenario(pilot, app):
        await select(pilot, app, "LCD_FILL")
        await pick(pilot, "color", "red")
        app.query_one("#arg-color", Input).value = "0x07E0"
        await send(pilot)
        assert rig.requests() == ["command=LCD_FILL color=0x07E0"]

    drive(rig, scenario)


def test_typed_colour_name_is_sent_as_its_value():
    rig = Rig()

    async def scenario(pilot, app):
        await select(pilot, app, "LCD_FILL")
        app.query_one("#arg-color", Input).value = "Red"
        await send(pilot)
        assert rig.requests() == [f"command=LCD_FILL color={value_of('red')}"]

    drive(rig, scenario)


@pytest.mark.parametrize("state", ["off", "on"])
def test_blank_colour_is_not_sent(state):
    """TOUCH_DRAW has no default colour: the blank line sends no color, state=off takes none."""
    rig = Rig()

    async def scenario(pilot, app):
        await select(pilot, app, "TOUCH_DRAW")
        assert app.query_one("#pick-color", Select).value is Select.NULL
        if state == "on":
            app.query_one("#arg-state", Select).value = "on"
            app.query_one("#arg-radius", Input).value = "4"
            await pick(pilot, "color", "blue")
        await send(pilot)
        expected = {"off": "command=TOUCH_DRAW state=off",
                    "on": f"command=TOUCH_DRAW state=on radius=4 color={value_of('blue')}"}
        assert rig.requests() == [expected[state]]

    drive(rig, scenario)


def test_free_form_shows_the_colour_in_hex():
    rig = Rig()

    async def scenario(pilot, app):
        await select(pilot, app, "LCD_FILL")
        await pick(pilot, "color", "orange")
        await check_free(pilot, app)
        assert app.query_one("#free-line", Input).value == f"color={value_of('orange')}"
        await send(pilot)
        assert rig.requests() == [f"command=LCD_FILL color={value_of('orange')}"]

    drive(rig, scenario)


def test_typed_colour_error_sends_nothing():
    rig = Rig()

    async def scenario(pilot, app):
        await select(pilot, app, "LCD_FILL")
        app.query_one("#arg-color", Input).value = "pink"
        await send(pilot)
        assert rig.requests() == []
        message = text(app, "#err-color")
        assert message.startswith("color: RGB565 colour: ") and message.endswith(", or a colour name of colors.yaml")
        assert "Not sent" in text(app, "#form-error")

    drive(rig, scenario)


@pytest.mark.parametrize("answer", ["no", "escape", "enter"])
def test_confirmation_refused_sends_nothing(answer):
    rig = Rig()

    async def scenario(pilot, app):
        await select(pilot, app, "QSPI_ERASE")
        await pilot.click("#send")
        await wait_for(pilot, lambda: isinstance(app.screen, ConfirmScreen), "the confirmation")
        await pilot.pause()
        if answer == "no":
            await pilot.click("#no")
        else:
            await pilot.press(answer)  # The focus is on No
        await wait_for(pilot, lambda: not isinstance(app.screen, ConfirmScreen), "the confirmation to close")
        await pilot.pause(0.2)  # A wrong answer would have written by now
        assert rig.requests() == []
        await send(pilot, confirm=True)
        assert rig.requests() == ["command=QSPI_ERASE addr=0x00FF0000"]

    drive(rig, scenario)


def test_send_only_in_a_session():
    rig = Rig()

    async def scenario(pilot, app):
        assert not app.query_one("#send", Button).disabled
        await pilot.press("ctrl+b")
        await until(pilot, app, State.DISCONNECTED)
        assert app.query_one("#send", Button).disabled
        assert rig.port.closed

    drive(rig, scenario)


# Faults

def test_timeout_loses_the_session_and_recover():
    rig = Rig()

    async def scenario(pilot, app):
        await select(pilot, app, "LED_GET")
        rig.silent = True
        await send(pilot)
        await until(pilot, app, State.SESSION_LOST)
        assert "LED_GET" in text(app, "#result")
        assert "Press Recover" in text(app, "#message")
        assert app.query_one("#send", Button).disabled
        sent = rig.requests().count("command=LED_GET")
        rig.silent = False
        await pilot.press("ctrl+r")
        await until(pilot, app, State.CONNECTED)
        assert rig.requests().count("command=LED_GET") == sent  # Never sent again (section 8.3)

    drive(rig, scenario)


def test_unexpected_reset_shows_its_cause():
    rig = Rig()

    async def scenario(pilot, app):
        assert "reset=PIN (0x04000000)" in text(app, "#status")
        rig.port.incoming += SW_BANNER
        await until(pilot, app, State.SESSION_LOST)
        assert "unexpected reset=SW (0x14000000)" in text(app, "#status")
        await pilot.press("f7")
        await until(pilot, app, State.CONNECTED)
        assert "unexpected" not in text(app, "#status")

    drive(rig, scenario)


def test_busy_port_names_its_holder():
    rig = Rig()
    rig.holder = HOLDER

    async def scenario(pilot, app):
        await wait_for(pilot, lambda: "held by" in text(app, "#message"), "the busy port message")
        assert app.session.state is State.DISCONNECTED
        assert f"held by {HOLDER}" in text(app, "#message")
        rig.holder = None
        await pilot.press("ctrl+n")
        await until(pilot, app, State.CONNECTED)

    drive(rig, scenario, connected=False)


# Keys

def test_keys_work_from_a_field_and_quit_frees_the_port():
    rig = Rig()

    async def scenario(pilot, app):
        monitor = app.query_one(Monitor)
        await pilot.press("f2")
        await pilot.pause()
        assert not monitor.display
        await pilot.press("ctrl+t")
        await pilot.pause()
        assert monitor.display
        await select(pilot, app, "QSPI_READ")
        app.query_one("#arg-addr", Input).focus()
        await pilot.press("ctrl+b")
        await until(pilot, app, State.DISCONNECTED)
        await pilot.press("ctrl+n")
        await until(pilot, app, State.CONNECTED)
        app.query_one("#arg-addr", Input).focus()
        await pilot.press("ctrl+l")
        await pilot.pause(0.3)

    app = drive(rig, scenario)
    assert app.return_code == 0
    assert rig.port.closed


# Entry point

def test_entry_point_bad_bench(capsys):
    assert hil_tui.main(["--bench", "/nonexistent/bench.yaml"]) == hil_tui.EXIT_USAGE
    error = capsys.readouterr().err
    assert error.startswith("hil_tui.py: ") and error.count("\n") == 1


def test_entry_point_bad_catalogue(tmp_path, capsys):
    bad = tmp_path / "commands.yaml"
    bad.write_text("schema_version: 1\ncommands: {}\n", encoding="utf-8")
    assert hil_tui.main(["--catalog", str(bad)]) == hil_tui.EXIT_USAGE
    error = capsys.readouterr().err
    assert "catalogue" in error and error.count("\n") == 1


def test_entry_point_passes_the_port(monkeypatch):
    seen = {}

    class FakeApp:
        def __init__(self, bench, catalog, port=None):
            seen.update(bench=bench, catalog=catalog, port=port)

        def run(self):
            seen["run"] = True

    monkeypatch.setattr("ui.app.HilApp", FakeApp)
    assert hil_tui.main(["--port", "/dev/ttyACM1"]) == 0
    assert seen["port"] == "/dev/ttyACM1" and seen["run"]
    assert set(seen["catalog"].names()) == set(NAMES)
