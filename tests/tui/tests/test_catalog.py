"""Host tests of core/catalog.py against tests/tui/config/commands.yaml.

No board. The tests check that the catalogue and hil_protocol.h hold the same
command names, in both directions (C1), that the catalogue merges with the
CAPS list, that destructive commands are marked, and that the form checks
follow tests/protocol.md section 6. Broken catalogues written in tmp_path
check that the loader names the faulty field. The text type has its own
catalogue in tmp_path: typed in ASCII, sent in hexadecimal, spaces kept.
The colour names of tests/host/config/colors.yaml are checked against the
file read again here, and broken colour files in tmp_path check that the
loader names the faulty entry.

Not tested here: the checks between arguments (QSPI_READ addr + len,
QSPI_WRITE page), which stay with the firmware, and sending the commands to
the board (tests/test_catalog_board.py).

Version: 1.7
Date: 04/12/2026
Author: Z. BEN-AKKA
History:
  1.0  09/11/2026  Initial version.
  1.1  20/11/2026  LCD_CIRCLE also requires LCD_INIT (protocol 1.4).
  1.2  20/11/2026  LCD_LINE also requires LCD_INIT (protocol 1.4).
  1.3  25/11/2026  Add the text type tests.
  1.4  25/11/2026  LCD_TEXT also requires LCD_INIT (protocol 1.5).
  1.5  26/11/2026  TOUCH_DRAW also requires LCD_INIT (protocol 1.6).
  1.6  26/11/2026  Add the colour name tests.
  1.7  04/12/2026  Docstring: the catalogue is in tests/tui/config.
"""

import pytest
import yaml

from cases.expected import COMMANDS
from core.catalog import (DEFAULT_COLORS, ArgumentError, CatalogError, EntryStatus, check_value, default_text,
                          firmware_names, load, wire_text)

CATALOGUE = load()

LCD_AFTER_INIT = ["LCD_CLOCK", "LCD_TIMING", "LCD_LAYER", "LCD_SCAN", "LCD_FILL", "LCD_PIXEL", "LCD_CIRCLE",
                  "LCD_LINE", "LCD_TEXT", "TOUCH_DRAW"]


# Firmware and catalogue: C1, both directions

def test_every_firmware_command_is_in_the_catalogue():
    missing = [name for name in firmware_names() if name not in CATALOGUE.commands]
    assert not missing, f"in hil_protocol.h, not in commands.yaml: {missing}"


def test_every_catalogue_command_is_in_the_firmware():
    header = firmware_names()
    extra = [name for name in CATALOGUE.names() if name not in header]
    assert not extra, f"in commands.yaml, not in hil_protocol.h: {extra}"


def test_firmware_names_reads_quoted_names_only(tmp_path):
    header = tmp_path / "hil_protocol.h"
    header.write_text(
        '#define HIL_CMD_HELLO "HELLO"\n'
        '#  define HIL_CMD_CAPS   "CAPS"\n'
        "#define HIL_CMD_NAME_MAX_LEN 32u\n"
        '#define HIL_KEY_ID "id"\n'
    )
    assert firmware_names(header) == ["HELLO", "CAPS"]


# CAPS merge: README.md section 4.2

def test_caps_of_protocol_1_3_gives_typed_forms():
    entries = CATALOGUE.merge(COMMANDS)
    assert [entry.name for entry in entries] == COMMANDS
    assert all(entry.status is EntryStatus.TYPED for entry in entries)


def test_merge_free_and_absent():
    caps = ["NEW_CMD"] + COMMANDS[:-1]
    entries = CATALOGUE.merge(caps)
    assert [entry.name for entry in entries] == caps + [COMMANDS[-1]]
    assert entries[0].status is EntryStatus.FREE
    assert entries[0].command is None
    assert entries[-1].status is EntryStatus.ABSENT
    assert entries[-1].command is CATALOGUE.commands[COMMANDS[-1]]


# Marked commands: C1

def test_only_flash_writes_ask_for_confirmation():
    # protocol.md section 6.6: erase and write change the test area
    marked = [name for name, command in CATALOGUE.commands.items() if command.needs_confirmation]
    assert marked == ["QSPI_ERASE", "QSPI_WRITE"]


def test_lcd_commands_require_lcd_init():
    # protocol.md section 6.12: BUSY before LCD_INIT
    requiring = [name for name, command in CATALOGUE.commands.items() if command.requires == "LCD_INIT"]
    assert requiring == LCD_AFTER_INIT


# Form checks: protocol.md section 6

@pytest.mark.parametrize("name", CATALOGUE.names())
def test_defaults_are_accepted(name):
    command = CATALOGUE.commands[name]
    values = {arg.name: default_text(arg) for arg in command.args}
    assert list(CATALOGUE.check(name, values)) == [arg.name for arg in command.args if values[arg.name]]


@pytest.mark.parametrize("name, values", [
    ("QSPI_READ", {"addr": "0xff0000", "len": "32"}),
    ("QSPI_READ", {"addr": "0x0", "len": "1"}),
    ("QSPI_ERASE", {"addr": "0x00FFF000"}),
    ("QSPI_WRITE", {"addr": "0x00FFFFFF", "data": "ab"}),
    ("GPIO_CONFIG", {"port": "K", "pin": "15"}),
    ("LED_SET", {"state": "off"}),
    ("LCD_SCAN", {"ms": "1000"}),
    ("LCD_FILL", {"color": "0xffff"}),
    ("LCD_FILL", {"color": "0x0"}),
    ("LCD_PIXEL", {"x": "479", "y": "271"}),
], ids=["lowercase_hex", "one_digit", "last_block", "last_byte", "last_port_pin", "enum", "max_window",
        "max_color", "short_color", "last_pixel"])
def test_check_accepts(name, values):
    # Sent as typed: the firmware accepts either digit case (section 6.6)
    assert CATALOGUE.check(name, values) == values


def test_empty_optional_argument_is_left_out():
    assert CATALOGUE.check("CAPS", {"start": "  "}) == {}
    assert CATALOGUE.check("CAPS", {}) == {}


def test_values_are_stripped():
    assert CATALOGUE.check("LCD_SCAN", {"ms": " 500 "}) == {"ms": "500"}


@pytest.mark.parametrize("name, values, arg", [
    ("QSPI_READ", {"addr": "0x00FF0000", "len": "04"}, "len"),
    ("QSPI_READ", {"addr": "0x00FF0000", "len": "0"}, "len"),
    ("QSPI_READ", {"addr": "0x00FF0000", "len": "33"}, "len"),
    ("QSPI_READ", {"addr": "00FF0000", "len": "4"}, "addr"),
    ("QSPI_READ", {"addr": "0X00FF0000", "len": "4"}, "addr"),
    ("QSPI_READ", {"addr": "0x123456789", "len": "4"}, "addr"),
    ("QSPI_READ", {"addr": "0x01000000", "len": "4"}, "addr"),
    ("QSPI_ERASE", {"addr": "0x00FF0100"}, "addr"),
    ("QSPI_ERASE", {"addr": "0x00FE0000"}, "addr"),
    ("QSPI_WRITE", {"addr": "0x00FF0000", "data": "ABC"}, "data"),
    ("QSPI_WRITE", {"addr": "0x00FF0000", "data": "00" * 33}, "data"),
    ("QSPI_WRITE", {"addr": "0x00FF0000", "data": "0G"}, "data"),
    ("GPIO_CONFIG", {"port": "L", "pin": "1"}, "port"),
    ("GPIO_CONFIG", {"port": "i", "pin": "1"}, "port"),
    ("GPIO_CONFIG", {"port": "IJ", "pin": "1"}, "port"),
    ("GPIO_CONFIG", {"port": "I", "pin": "16"}, "pin"),
    ("LED_SET", {"state": "ON"}, "state"),
    ("LED_SET", {}, "state"),
    ("LED_SET", {"state": "on", "level": "1"}, "level"),
    ("LCD_SCAN", {"ms": "99"}, "ms"),
    ("LCD_FILL", {"color": "0x10000"}, "color"),
    ("LCD_FILL", {"color": "F800"}, "color"),
    ("LCD_PIXEL", {"x": "480", "y": "0"}, "x"),
    ("LCD_PIXEL", {"x": "0", "y": "272"}, "y"),
], ids=["leading_zero", "len_zero", "len_too_big", "no_prefix", "uppercase_prefix", "nine_digits",
        "beyond_flash", "not_aligned", "below_test_area", "odd_digits", "too_many_bytes", "bad_digit",
        "port_after_k", "lowercase_port", "two_letters", "pin_too_big", "uppercase_enum", "missing",
        "unknown_argument", "window_too_short", "color_too_big", "color_no_prefix", "x_too_big",
        "y_too_big"])
def test_check_rejects(name, values, arg):
    with pytest.raises(ArgumentError) as error:
        CATALOGUE.check(name, values)
    assert error.value.arg == arg


def test_check_unknown_command():
    with pytest.raises(KeyError):
        CATALOGUE.check("NO_SUCH_COMMAND", {})


# Schema: the loader names the faulty field

BASE_ENTRY = """\
  LED_SET:
    group: LED
    summary: Drive LD1
    spec: "6.4"
    args:
      state: {type: enum, values: ["on", "off"]}
"""


def write_catalogue(tmp_path, entries=BASE_ENTRY, version=1):
    path = tmp_path / "commands.yaml"
    path.write_text(f"schema_version: {version}\ncommands:\n{entries}")
    return path


def test_minimal_catalogue_loads(tmp_path):
    assert load(write_catalogue(tmp_path)).names() == ["LED_SET"]


@pytest.mark.parametrize("old, new, field", [
    ('values: ["on", "off"]', "values: [on, off]", "LED_SET.state.values"),
    ("group: LED", "group: LED\n    colour: red", "LED_SET"),
    ("type: enum", "type: float", "LED_SET.state.type"),
    ('values: ["on", "off"]', "default: x", "LED_SET.state"),
    ("group: LED", "group: LED\n    effect: dangerous", "LED_SET.effect"),
    ("group: LED", "group: LED\n    requires: LCD_INIT", "LED_SET.requires"),
    ('values: ["on", "off"]}', 'values: ["on", "off"], default: toggle}', "LED_SET.state.default"),
    ("state:", "id:", "LED_SET.id"),
    ("spec: \"6.4\"", "spec: \"\"", "LED_SET.spec"),
    ("LED_SET:", "led_set:", "led_set"),
], ids=["bare_on_off", "unknown_field", "unknown_type", "missing_parameter", "bad_effect",
        "unknown_requires", "default_not_in_values", "reserved_key", "empty_spec", "lowercase_name"])
def test_load_rejects(tmp_path, old, new, field):
    assert old in BASE_ENTRY
    with pytest.raises(CatalogError, match=f"^{field}"):
        load(write_catalogue(tmp_path, BASE_ENTRY.replace(old, new)))


@pytest.mark.parametrize("arg, field", [
    ("{type: int, min: 1, max: 5, default: 6}", "CMD.n.default"),
    ("{type: int, min: 5, max: 1}", "CMD.n"),
    ("{type: hex, digits: [1, 2], min: 0, max: 0x100}", "CMD.n.max"),
    ("{type: hex, digits: [1, 8], min: 0, max: 0xFF, multiple_of: 0}", "CMD.n.multiple_of"),
    ("{type: hexdata, bytes: [0, 32]}", "CMD.n.bytes"),
    ("{type: letter, min: K, max: A}", "CMD.n"),
    ("{type: color, default: 0x10000}", "CMD.n.default"),
    ("{type: color, default: \"0xF800\"}", "CMD.n.default"),
    ("{type: int, min: 0, max: 9, required: maybe}", "CMD.n.required"),
    ("{type: text, bytes: [0, 20]}", "CMD.n.bytes"),
    ("{type: text, bytes: [1, 4], default: \"Hello\"}", "CMD.n.default"),
    ("{type: text, bytes: [1, 20], default: 5}", "CMD.n.default"),
], ids=["default_out_of_range", "min_above_max", "max_beyond_digits", "zero_step", "zero_bytes",
        "letters_reversed", "color_too_big", "default_as_text", "required_not_boolean", "text_zero_bytes",
        "text_default_too_long", "text_default_as_number"])
def test_load_rejects_argument(tmp_path, arg, field):
    entry = f'  CMD:\n    group: G\n    summary: s\n    spec: "6.1"\n    args:\n      n: {arg}\n'
    with pytest.raises(CatalogError, match=f"^{field}"):
        load(write_catalogue(tmp_path, entry))


def test_load_rejects_schema_version(tmp_path):
    with pytest.raises(CatalogError, match="schema_version"):
        load(write_catalogue(tmp_path, version=2))


def test_load_rejects_missing_file(tmp_path):
    with pytest.raises(CatalogError, match="commands.yaml"):
        load(tmp_path / "commands.yaml")


# Text type: typed in ASCII, sent in hexadecimal

TEXT_ENTRY = """\
  CMD:
    group: G
    summary: s
    spec: "6.1"
    args:
      n: {type: text, bytes: [1, 20], default: "Hello"}
"""


@pytest.fixture
def text_catalogue(tmp_path):
    return load(write_catalogue(tmp_path, TEXT_ENTRY))


@pytest.mark.parametrize("typed, sent", [
    ("Hello", "48656C6C6F"),
    ("a b=c", "6120623D63"),
    (" x ", "207820"),
    ("   ", "202020"),
    ("~", "7E"),
    ("A" * 20, "41" * 20),
], ids=["word", "space_and_equal", "outer_spaces", "spaces_only", "last_character", "longest"])
def test_text_is_sent_in_hexadecimal(text_catalogue, typed, sent):
    assert text_catalogue.check("CMD", {"n": typed}) == {"n": sent}


@pytest.mark.parametrize("typed, message", [
    ("", "required"),
    ("A" * 21, "1 to 20 characters"),
    ("é", "printable ASCII characters only"),
    ("a\tb", "printable ASCII characters only"),
    ("\x7f", "printable ASCII characters only"),
], ids=["empty", "too_long", "accent", "tab", "delete"])
def test_text_rejects(text_catalogue, typed, message):
    with pytest.raises(ArgumentError) as error:
        text_catalogue.check("CMD", {"n": typed})
    assert (error.value.arg, error.value.message) == ("n", message)


def test_wire_text(text_catalogue):
    # The free form: nothing is checked, and only the text type is converted
    arg = text_catalogue.commands["CMD"].args[0]
    assert default_text(arg) == "Hello"
    assert wire_text(arg, "é") == "C3A9"
    assert wire_text(arg, "a" * 22) == "61" * 22
    assert wire_text(CATALOGUE.commands["LCD_SCAN"].args[0], "500") == "500"


# Colour names: colors.yaml, sent as their RGB565 value

def test_colours_follow_the_file():
    # The file read again here: same names, aliases and values, in file order
    raw = yaml.safe_load(DEFAULT_COLORS.read_text(encoding="utf-8"))["colors"]
    expected = [(name, tuple(entry["aliases"]), f"0x{int(entry['rgb565'], 16):04X}") for name, entry in raw.items()]
    assert [(color.name, color.aliases, color.value) for color in CATALOGUE.colors] == expected


@pytest.mark.parametrize("typed, sent", [
    ("red", "0xF800"),
    ("rouge", "0xF800"),
    ("Black", "0x0000"),
    ("NOIR", "0x0000"),
    ("grise", "0x8410"),
    ("cyan", "0x07FF"),
    (" blue ", "0x001F"),
    ("white", "0xFFFF"),
], ids=["name", "alias", "capital", "alias_uppercase", "second_alias", "no_alias", "spaces", "white"])
def test_colour_name_is_sent_as_its_value(typed, sent):
    # Values of colors.yaml, the palette of 10-touch-paint
    assert CATALOGUE.check("LCD_FILL", {"color": typed}) == {"color": sent}


@pytest.mark.parametrize("name, values, sent", [
    ("LCD_TEXT", {"x": "0", "y": "0", "font": "4bpp", "color": "jaune", "bg": "bleu", "data": "Hi"},
     {"color": "0xFFE0", "bg": "0x001F"}),
    ("LCD_CIRCLE", {"x": "240", "y": "136", "radius": "20", "color": "magenta"}, {"color": "0xF81F"}),
    ("LCD_LINE", {"x0": "0", "y0": "0", "x1": "9", "y1": "9", "radius": "4", "color": "vert"}, {"color": "0x07E0"}),
    ("TOUCH_DRAW", {"state": "on", "radius": "4", "color": "orange"}, {"color": "0xFD20"}),
], ids=["text_color_and_bg", "circle", "line", "touch_draw"])
def test_colour_names_in_every_colour_argument(name, values, sent):
    result = CATALOGUE.check(name, values)
    assert {key: result[key] for key in sent} == sent


def test_colour_values_are_normalised(tmp_path):
    # A short or lowercase value of colors.yaml is sent as 0x and 4 uppercase digits
    path = tmp_path / "colors.yaml"
    path.write_text('schema_version: 1\ncolors:\n  dark: {rgb565: "0xf8", aliases: []}\n', encoding="utf-8")
    catalogue = load(colors=path)
    assert catalogue.colors[0].value == "0x00F8"
    assert catalogue.check("LCD_FILL", {"color": "dark"}) == {"color": "0x00F8"}


@pytest.mark.parametrize("typed", ["0x07e0", "0xF800"], ids=["lowercase", "uppercase"])
def test_hex_colour_is_sent_as_typed(typed):
    assert CATALOGUE.check("LCD_FILL", {"color": typed}) == {"color": typed}


@pytest.mark.parametrize("typed", ["violet", "#F800", "0x", "0xG000", "0x10000"],
                         ids=["unknown_name", "hash", "prefix_only", "bad_digit", "too_big"])
def test_colour_rejects(typed):
    with pytest.raises(ArgumentError) as error:
        CATALOGUE.check("LCD_FILL", {"color": typed})
    assert error.value.arg == "color" and "colors.yaml" in error.value.message


@pytest.mark.parametrize("text, value", [("0xF800", None), ("violet", None), ("", None), ("Gris", "0x8410")],
                         ids=["hex", "unknown", "empty", "alias"])
def test_color_value(text, value):
    assert CATALOGUE.color_value(text) == value


def test_check_value_alone_takes_hex_only():
    # The defaults of commands.yaml are checked without the catalogue: they stay in hexadecimal
    arg = CATALOGUE.commands["LCD_FILL"].args[0]
    assert check_value(arg, "0x0000") == "0x0000"
    with pytest.raises(ArgumentError):
        check_value(arg, "red")


GOOD_COLORS = DEFAULT_COLORS.read_text(encoding="utf-8")


@pytest.mark.parametrize("text, message", [
    (None, "No such file"),
    ("colors: [", "while parsing"),
    (GOOD_COLORS.replace("schema_version: 1", "schema_version: 2"), "schema_version must be 1"),
    ("schema_version: 1\ncolors: {}\n", "colors must be a non-empty mapping"),
    (GOOD_COLORS.replace("aliases: [rouge]}", "aliases: [rouge], x: 1}"), "red: must be {rgb565, aliases}"),
    (GOOD_COLORS.replace('rgb565: "0xF800"', "rgb565: 0xF800"), "red.rgb565: must be a quoted"),
    (GOOD_COLORS.replace('rgb565: "0xF800"', 'rgb565: "F800"'), "red.rgb565: must be a quoted"),
    (GOOD_COLORS.replace('rgb565: "0xF800"', 'rgb565: "0x1F800"'), "red.rgb565: must be a quoted"),
    (GOOD_COLORS.replace("aliases: [rouge]", "aliases: rouge"), "red.aliases: must be a list"),
    (GOOD_COLORS.replace("aliases: [rouge]", "aliases: [1]"), "red: the name and its aliases must be texts"),
    (GOOD_COLORS.replace("aliases: [rouge]", 'aliases: [""]'), "red: the name and its aliases must be texts"),
    (GOOD_COLORS.replace("aliases: [rouge]", "aliases: [Noir]"), "red: Noir is defined twice"),
    (GOOD_COLORS.replace("aliases: [rouge]", "aliases: [Rouge, rouge]"), "red: rouge is defined twice"),
    (GOOD_COLORS.replace("aliases: [rouge]", 'aliases: ["0x1"]'), "red: 0x1 looks like an RGB565 value"),
], ids=["missing", "not_yaml", "schema_version", "empty", "extra_field", "unquoted", "no_prefix", "too_long",
        "aliases_not_list", "alias_number", "alias_empty", "defined_twice", "defined_twice_case", "name_like_hex"])
def test_load_rejects_colours(tmp_path, text, message):
    path = tmp_path / "colors.yaml"
    if text is not None:
        assert text != GOOD_COLORS
        path.write_text(text, encoding="utf-8")
    with pytest.raises(CatalogError) as error:
        load(colors=path)
    assert message in str(error.value)
