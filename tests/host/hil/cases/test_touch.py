"""TOUCH_ID, TOUCH_READ and TOUCH_DRAW: protocol.md sections 6.20 to 6.22 and 6.26.

Each test starts after the two commands were found in the CAPS list (section
3.4). The chip identifier comes from cases/expected.py, not from the firmware.
TOUCH_ID right after a reset checks the start time rule of section 6.20: the
request most likely arrives before 300 ms, and the firmware waits instead of
failing. points=0 needs that nobody touches the screen during the run (section
6.20, note); it also covers a TD_STATUS count above 5 read as no touch. A
rejected request must leave the state unchanged (section 7.1).

The TOUCH_DRAW tests without operator also need an untouched screen: BUSY
before LCD_INIT, on then off gives zeros and draws nothing, off when stopped
and a second off, a second on, LCD_INIT during the mode, the rejected
requests sent while the mode runs (off then gives zeros and the centre pixel
stays white), and 200 HELLO during the mode, each with its END in time; the
longest round trip, stopped and in the mode, goes to the log. That last test
allows a touch: off must give errors=0, its points and strokes are logged.

The corner, accuracy and drawing tests need an operator and run only with
HIL_OPERATOR=1. Their instructions go to the terminal and to the logger
hil.operator, which the TUI shows on its progress line. The corner tests ask
for a touch near the top-left, then the top-right corner, and check the
position, which also checks the axis swap.
The accuracy tests draw five black discs one after the other, at random
positions on a white screen (LCD_FILL, LCD_CIRCLE, section 6.23), and check
that the touched point is inside each disc. The screen is made white once;
the disc then moves: the previous one is painted white, so the screen does
not flash between two targets. Once the last disc is touched, it is painted
white too. The positions come from a seed written in the log;
HIL_TOUCH_SEED=<n> replays a series. The drawing test works like the
10-touch-paint application, in one colour (the protocol has no rectangle for
a colour bar): HIL_DRAW_COLOR=<name or 0x...> chooses it, black by default;
the names and their French aliases come from tests/host/config/colors.yaml,
and white, invisible on the white screen, is refused. The firmware draws:
TOUCH_DRAW state=on radius=4 starts its mode, which polls the controller every
10 ms and draws a disc, or a stroke from the previous point. The host only
records the points with TOUCH_READ until the screen is released for 3 s, then
sends state=off: errors must be 0 and points at least 10. The firmware and
host counts go to the log, not compared: the two sample at different times.
Host points inside a stroke, not its ends, are read back with LCD_PIXEL after
off, which also checks that off keeps the drawing.

Not tested: DEVICE_TIMEOUT and DEVICE_ERROR, which need a missing controller
or a faulty bus, the points after the first, which TOUCH_READ does not report,
and the drawn pixels against the firmware samples, which the host cannot see.

Version: 1.6
Date: 27/11/2026
Author: Z. BEN-AKKA
History:
  1.0  20/11/2026  Initial version.
  1.1  20/11/2026  Add the accuracy tests: touch five discs drawn at random positions.
  1.2  20/11/2026  Add the drawing test, as in the 10-touch-paint application.
  1.3  20/11/2026  Drawing test: one LCD_LINE per point instead of one LCD_CIRCLE per disc.
  1.4  20/11/2026  Drawing test: colour chosen with HIL_DRAW_COLOR, names from colors.yaml.
  1.5  23/11/2026  Operator instructions, corner tests included, on the logger hil.operator for the TUI.
  1.6  27/11/2026  Drawing test with the TOUCH_DRAW mode of the firmware; tests of the mode without operator.
"""

import logging
import math
import os
import random
import re
import time
from pathlib import Path

import pytest
import yaml

from cases.expected import LCD_HEIGHT, LCD_WIDTH, TOUCH_CHIP_ID, TOUCH_DRAW_RADIUS_MAX, TOUCH_MAX_POINTS

pytestmark = pytest.mark.touch

TOUCH_COMMANDS = ("TOUCH_ID", "TOUCH_READ")
CHIP_ID = f"0x{TOUCH_CHIP_ID:02X}"

OPERATOR = os.environ.get("HIL_OPERATOR") == "1"
TOUCH_WAIT = 10.0   # Seconds given to the operator for one touch
POLL = 0.05         # Seconds between two TOUCH_READ while waiting
CORNER_SIZE = 60    # Pixels from the edge that count as the corner

TARGETS = 5
TARGET_RADIUS = 20  # Pixels
TARGET_MARGIN = 10  # Pixels between a disc and the screen edge
WHITE, BLACK = "0xFFFF", "0x0000"
SEED = int(os.environ.get("HIL_TOUCH_SEED", time.time_ns() % 1_000_000))
_low = TARGET_RADIUS + TARGET_MARGIN
_rng = random.Random(SEED)
TARGET_CENTRES = [(_rng.randint(_low, LCD_WIDTH - 1 - _low), _rng.randint(_low, LCD_HEIGHT - 1 - _low))
                  for _ in range(TARGETS)]

BRUSH_RADIUS = 4      # Pixels, BRUSH_R of 10-touch-paint
DRAW_END = 3.0        # Seconds released that end the drawing
DRAW_MAX = 60.0       # Longest drawing, in seconds
DRAW_MIN_POINTS = 10  # Touched points needed for a drawing
DRAW_CHECKED = 20     # Drawn points read back with LCD_PIXEL, at most
COLORS_FILE = Path(__file__).resolve().parents[2] / "config" / "colors.yaml"
HEX_COLOR = re.compile(r"0x[0-9A-Fa-f]{1,4}")  # RGB565 argument, section 6.12

log = logging.getLogger("hil.operator")  # Instructions: the TUI shows them on its progress line
_target = {"centre": None}  # Disc on the screen, kept from one accuracy test to the next


def assert_rejected(response) -> None:
    assert (response.status, response.code) == ("ERR", "INVALID_ARGUMENT")


@pytest.fixture
def touch(fresh_board):
    """The session board, touch commands supported."""
    for command in TOUCH_COMMANDS:
        fresh_board.require(command)
    return fresh_board


@pytest.fixture
def touch_reset(fresh_board):
    """The board right after a reset, touch commands supported."""
    fresh_board.start_session()
    for command in TOUCH_COMMANDS:
        fresh_board.require(command)
    return fresh_board


def test_touch_id(touch):
    response = touch.request("TOUCH_ID")
    assert response.ok
    assert response.fields == {"chip_id": CHIP_ID}


def test_touch_id_after_reset(touch_reset):
    """Sent at once after the banner: the firmware waits for the controller (section 6.20)."""
    response = touch_reset.request("TOUCH_ID")
    assert response.ok
    assert response.fields == {"chip_id": CHIP_ID}


def test_touch_read_untouched(touch):
    response = touch.request("TOUCH_READ")
    assert response.ok
    assert response.fields == {"points": "0"}


def test_touch_read_after_lcd_init(touch):
    """The touch commands do not depend on the LCD (section 6.20)."""
    touch.require("LCD_INIT")
    assert touch.request("LCD_INIT").ok
    response = touch.request("TOUCH_READ")
    assert response.ok
    assert response.fields == {"points": "0"}


@pytest.mark.parametrize("command, unchanged", [
    ("TOUCH_ID", {"chip_id": CHIP_ID}),
    ("TOUCH_READ", {"points": "0"}),
], ids=["TOUCH_ID", "TOUCH_READ"])
def test_touch_extra_argument(touch, command, unchanged):
    assert_rejected(touch.request(command, x=1))
    response = touch.request(command)
    assert response.ok
    assert response.fields == unchanged


# TOUCH_DRAW drawing mode (section 6.26), without operator: nobody touches the screen

DRAW_COMMANDS = ("TOUCH_DRAW", "LCD_INIT", "LCD_FILL", "LCD_PIXEL")
CENTRE = {"x": LCD_WIDTH // 2, "y": LCD_HEIGHT // 2}
STOPPED = {"points": "0", "strokes": "0", "errors": "0"}
DRAW_ON = {"state": "on", "radius": BRUSH_RADIUS, "color": BLACK}
WAIT_STEPS = 0.5      # Seconds of mode, about 50 steps of 10 ms
LINK_REQUESTS = 200   # HELLO sent during the mode


@pytest.fixture
def drawing(touch):
    """LCD_INIT on a white screen, TOUCH_DRAW supported; the mode is stopped and the screen white after."""
    for command in DRAW_COMMANDS:
        touch.require(command)
    assert touch.request("LCD_INIT").ok
    assert touch.request("LCD_FILL", color=WHITE).ok
    _target["centre"] = None  # The accuracy disc, if any, is gone
    yield touch
    touch.request("TOUCH_DRAW", state="off")  # Never left running; never hides a failure of the test
    touch.request("LCD_FILL", color=WHITE)


def stop_untouched(board) -> None:
    """off gives zeros, nothing was drawn at the centre."""
    response = board.request("TOUCH_DRAW", state="off")
    assert response.ok
    assert response.fields == STOPPED
    response = board.request("LCD_PIXEL", **CENTRE)
    assert response.ok
    assert response.fields["color"] == WHITE


def test_touch_draw_busy_before_lcd_init(touch_reset):
    """BUSY before LCD_INIT, for on and off alike (section 6.26)."""
    touch_reset.require("TOUCH_DRAW")
    for args in (DRAW_ON, {"state": "off"}):
        response = touch_reset.request("TOUCH_DRAW", **args)
        assert (response.status, response.code) == ("ERR", "BUSY")


def test_touch_draw_untouched(drawing):
    response = drawing.request("TOUCH_DRAW", **DRAW_ON)
    assert response.ok
    assert response.fields == {}
    time.sleep(WAIT_STEPS)
    stop_untouched(drawing)


def test_touch_draw_off_when_stopped(drawing):
    """off without on, and a second off: zeros (section 6.26)."""
    stop_untouched(drawing)
    stop_untouched(drawing)


def test_touch_draw_on_twice(drawing):
    """A second on while running only changes the radius and the colour."""
    assert drawing.request("TOUCH_DRAW", **DRAW_ON).ok
    response = drawing.request("TOUCH_DRAW", state="on", radius=TOUCH_DRAW_RADIUS_MAX, color="0xF800")
    assert response.ok
    assert response.fields == {}
    stop_untouched(drawing)


def test_touch_draw_lcd_init_keeps_the_mode(drawing):
    """LCD_INIT during the mode clears the stored point only: the mode goes on."""
    assert drawing.request("TOUCH_DRAW", **DRAW_ON).ok
    assert drawing.request("LCD_INIT").ok
    assert drawing.request("LCD_FILL", color=WHITE).ok
    time.sleep(WAIT_STEPS)
    stop_untouched(drawing)


@pytest.mark.parametrize("args", [
    {},
    {"state": "bad"},
    {"state": "on", "color": BLACK},
    {"state": "on", "radius": BRUSH_RADIUS},
    {**DRAW_ON, "radius": 0},
    {**DRAW_ON, "radius": TOUCH_DRAW_RADIUS_MAX + 1},
    {**DRAW_ON, "color": "0x10000"},
    {**DRAW_ON, "color": "red"},  # Names are a host matter: the firmware takes 0x only
    {"state": "off", "radius": BRUSH_RADIUS},
    {**DRAW_ON, "x": 1},
], ids=["no_state", "bad_state", "on_no_radius", "on_no_color", "radius_zero", "radius_above_max",
        "color_five_digits", "color_name", "off_with_radius", "extra_argument"])
def test_touch_draw_rejected(drawing, args):
    """Sent while the mode runs: INVALID_ARGUMENT, mode and framebuffer unchanged (section 7.1)."""
    assert drawing.request("TOUCH_DRAW", **DRAW_ON).ok
    assert_rejected(drawing.request("TOUCH_DRAW", **args))
    stop_untouched(drawing)


def hello_round_trips(board) -> list:
    """Seconds of each of LINK_REQUESTS HELLO exchanges; the adapter fails one without its END in time."""
    times = []
    for _ in range(LINK_REQUESTS):
        start = time.monotonic()
        assert board.request("HELLO").ok
        times.append(time.monotonic() - start)
    return times


def test_touch_draw_keeps_the_link(drawing):
    """The steps of the mode lose no byte and do not delay the END (section 8.2).

    A touch during the burst is allowed: it only adds bus reads and drawing to
    the steps, so off must give errors=0 but may count points.
    """
    idle = hello_round_trips(drawing)
    assert drawing.request("TOUCH_DRAW", **DRAW_ON).ok
    running = hello_round_trips(drawing)
    response = drawing.request("TOUCH_DRAW", state="off")
    logging.getLogger(__name__).info(  # Before the checks: the times stay in the log if one fails
        "HELLO round trip, %d requests: max %.1f ms stopped, %.1f ms in the mode; off gave %s",
        LINK_REQUESTS, max(idle) * 1000, max(running) * 1000, response.fields)
    assert response.ok
    assert set(response.fields) == set(STOPPED)
    assert response.fields["errors"] == "0"


def wait_for_points(board, touched: bool) -> dict:
    """Fields of the first TOUCH_READ with a point (touched) or without (released), within TOUCH_WAIT."""
    deadline = time.monotonic() + TOUCH_WAIT
    while time.monotonic() < deadline:
        response = board.request("TOUCH_READ")
        assert response.ok
        if (response.fields["points"] != "0") == touched:
            return response.fields
        time.sleep(POLL)
    pytest.fail(f"no {'touch' if touched else 'release'} within {TOUCH_WAIT} s")


@pytest.mark.skipif(not OPERATOR, reason="needs an operator: set HIL_OPERATOR=1")
@pytest.mark.parametrize("corner, in_corner", [
    ("top-left", lambda x, y: x < CORNER_SIZE and y < CORNER_SIZE),
    ("top-right", lambda x, y: x > LCD_WIDTH - CORNER_SIZE and y < CORNER_SIZE),
], ids=["top_left", "top_right"])
def test_touch_corner(touch, capsys, corner, in_corner):
    """Screen x is the controller Y register (section 6.20): a wrong swap fails top-right."""
    wait_for_points(touch, touched=False)  # The previous touch must not count
    tell(capsys, f"Touch the {corner} corner of the screen within {TOUCH_WAIT:.0f} s")
    fields = wait_for_points(touch, touched=True)
    points, x, y = int(fields["points"]), int(fields["x"]), int(fields["y"])
    assert 1 <= points <= TOUCH_MAX_POINTS
    assert x < LCD_WIDTH and y < LCD_HEIGHT
    assert in_corner(x, y), f"x={x} y={y} is not in the {corner} corner"


def tell(capsys, text: str) -> None:
    """Show text to the operator: in the terminal and, through the log, in the TUI."""
    log.info(text)
    with capsys.disabled():
        print(f"\n>>> {text}")


def move_target(board, centre) -> None:
    """Draw the black disc at centre; only the previous disc is erased, not the whole screen."""
    previous = _target["centre"]
    erased = None
    if previous is not None:
        px, py = previous
        erased = board.request("LCD_CIRCLE", x=px, y=py, radius=TARGET_RADIUS, color=WHITE)
    if erased is None or erased.code == "BUSY":  # First target, or a new session since: white screen once
        assert board.request("LCD_INIT").ok
        assert board.request("LCD_FILL", color=WHITE).ok
    else:
        assert erased.ok
    cx, cy = centre
    assert board.request("LCD_CIRCLE", x=cx, y=cy, radius=TARGET_RADIUS, color=BLACK).ok
    _target["centre"] = centre


@pytest.mark.skipif(not OPERATOR, reason="needs an operator: set HIL_OPERATOR=1")
@pytest.mark.parametrize("number, centre", list(enumerate(TARGET_CENTRES, 1)),
                         ids=[f"target{number}" for number in range(1, TARGETS + 1)])
def test_touch_accuracy(touch, capsys, number, centre):
    """The touched point is inside the black disc drawn on a white screen."""
    for command in ("LCD_INIT", "LCD_FILL", "LCD_CIRCLE"):
        touch.require(command)
    cx, cy = centre
    move_target(touch, centre)
    wait_for_points(touch, touched=False)
    tell(capsys, f"Target {number}/{TARGETS} (seed {SEED}): touch the black circle within {TOUCH_WAIT:.0f} s")
    fields = wait_for_points(touch, touched=True)
    if number == TARGETS:  # Last target touched: leave a white screen
        assert touch.request("LCD_CIRCLE", x=cx, y=cy, radius=TARGET_RADIUS, color=WHITE).ok
        _target["centre"] = None
    x, y = int(fields["x"]), int(fields["y"])
    distance = math.hypot(x - cx, y - cy)
    verdict = "inside" if distance <= TARGET_RADIUS else "outside"
    tell(capsys, f"Target {number}: centre ({cx}, {cy}), touched ({x}, {y}), {distance:.1f} px: {verdict}")
    assert distance <= TARGET_RADIUS, \
        f"touched ({x}, {y}) is {distance:.1f} px from ({cx}, {cy}), radius {TARGET_RADIUS}"


def load_colors(path: Path = COLORS_FILE) -> dict:
    """{name or alias, lower case: (name, value as 0x and 4 uppercase digits)} from colors.yaml."""
    table = {}
    for name, entry in yaml.safe_load(path.read_text(encoding="utf-8"))["colors"].items():
        value = f"0x{int(entry['rgb565'], 16):04X}"
        for key in [name, *entry["aliases"]]:
            if key.lower() in table:
                raise ValueError(f"{path.name}: {key} defined twice")
            table[key.lower()] = (name, value)
    return table


def draw_color(text: str, colors: dict) -> tuple:
    """(name, value) of a HIL_DRAW_COLOR text; ValueError if unknown, malformed or white."""
    text = text.strip()
    if HEX_COLOR.fullmatch(text):
        value = f"0x{int(text, 16):04X}"
        name = next((known for known, known_value in colors.values() if known_value == value), value)
    elif text.lower() in colors:
        name, value = colors[text.lower()]
    else:
        names = ", ".join(sorted({known for known, _ in colors.values()}))
        raise ValueError(f"HIL_DRAW_COLOR={text!r}: not a colour of {COLORS_FILE.name} ({names}) nor 0x and 1 to 4 "
                         f"hexadecimal digits")
    if value == WHITE:
        raise ValueError(f"HIL_DRAW_COLOR={text!r}: white is invisible on the white screen")
    return name, value


def record(board) -> list:
    """Strokes the host sees with TOUCH_READ until the screen is released for DRAW_END; the firmware draws."""
    strokes, current, released_since = [], None, None
    start = time.monotonic()
    while time.monotonic() - start < DRAW_MAX:
        response = board.request("TOUCH_READ")
        assert response.ok
        now = time.monotonic()
        if response.fields["points"] != "0":
            if current is None:
                current = []
                strokes.append(current)
            current.append((int(response.fields["x"]), int(response.fields["y"])))
            released_since = None
        else:
            current = None  # The next touch starts a new stroke
            released_since = released_since or now
            if now - released_since >= DRAW_END:
                break
    return strokes


def checked_points(strokes: list) -> list:
    """At most DRAW_CHECKED points read back: the ends of each stroke left out.

    The firmware samples every 10 ms and the host at each TOUCH_READ exchange, so
    the two see a stroke start and end at slightly different places.
    """
    inner = [point for stroke in strokes for point in stroke[1:-1]]
    return inner[::max(1, len(inner) // DRAW_CHECKED)][:DRAW_CHECKED]


@pytest.mark.skipif(not OPERATOR, reason="needs an operator: set HIL_OPERATOR=1")
def test_touch_draw(drawing, capsys):
    """Free drawing as in 10-touch-paint, drawn by the firmware mode; off keeps the drawing (section 6.26)."""
    try:
        name, color = draw_color(os.environ.get("HIL_DRAW_COLOR", "black"), load_colors())
    except ValueError as error:
        pytest.fail(str(error))  # Before anything is drawn
    wait_for_points(drawing, touched=False)
    assert drawing.request("TOUCH_DRAW", state="on", radius=BRUSH_RADIUS, color=color).ok
    tell(capsys, f"Draw on the screen with one finger in {name} ({color}); lift it for {DRAW_END:.0f} s to finish")
    wait_for_points(drawing, touched=True)  # First touch within TOUCH_WAIT
    strokes = record(drawing)
    response = drawing.request("TOUCH_DRAW", state="off")
    assert response.ok
    counts = {key: int(value) for key, value in response.fields.items()}
    seen = sum(len(stroke) for stroke in strokes)
    tell(capsys, f"Drawing done: firmware {counts['points']} points, {counts['strokes']} strokes, "
                 f"{counts['errors']} errors; host saw {seen} points, {len(strokes)} strokes")
    assert set(counts) == {"points", "strokes", "errors"}
    assert counts["errors"] == 0
    assert counts["points"] >= DRAW_MIN_POINTS, f"{counts['points']} points, at least {DRAW_MIN_POINTS} needed"
    assert counts["strokes"] >= 1
    points = checked_points(strokes)
    assert points, "no point inside a stroke to read back"
    for x, y in points:
        assert x < LCD_WIDTH and y < LCD_HEIGHT
        response = drawing.request("LCD_PIXEL", x=x, y=y)
        assert response.ok
        assert response.fields["color"] == color, f"({x}, {y}) touched but not drawn in {name}"
