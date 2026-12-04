"""Host tests of the purposes of the UART RX tests: the file and its ids.

No board, no Textual. The files of these tests are written in tmp_path; the
real rx_purposes.yaml is loaded too, and checked against the UART RX plan:
both list the same ids in the same order, and no file of ui/, core/,
plugins/ or hil_tui.py may name one, so a new test never needs the TUI code.

Not tested here: the Purpose window (test_ui_purpose.py).

Version: 1.0
Date: 01/12/2026
Author: Z. BEN-AKKA
History:
  1.0  01/12/2026  Initial version.
"""

import ast
from pathlib import Path

import pytest

from core import suites
from core.purposes import DEFAULT_FILE, PurposesError, empty, load

TUI_DIR = Path(__file__).resolve().parents[1]

GOOD = """\
schema_version: 1
tests:
  FAKE_A:
    purpose: "Proves A"
    checks: "Sends A"
    expected: "[FE] text, then A"
  FAKE_B:
    purpose: "Proves B"
    checks: "Sends B"
    expected: "B"
"""


def write(folder: Path, text: str) -> Path:
    path = folder / "rx_purposes.yaml"
    path.write_text(text, encoding="utf-8")
    return path


@pytest.fixture
def purposes(tmp_path):
    return load(write(tmp_path, GOOD))


# File

def test_load(purposes):
    assert purposes.ids() == ["FAKE_A", "FAKE_B"]
    entry = purposes.get("FAKE_A")
    assert (entry.id, entry.purpose, entry.checks) == ("FAKE_A", "Proves A", "Sends A")
    assert entry.expected == "[FE] text, then A"  # Kept as written, not read as markup


def test_get_absent(purposes):
    assert purposes.get("FAKE_C") is None


def test_empty():
    assert empty().ids() == []
    assert empty().get("FAKE_A") is None


def test_missing_unknown(purposes):
    assert purposes.missing(["FAKE_A", "FAKE_C"]) == ["FAKE_C"]
    assert purposes.unknown(["FAKE_A"]) == ["FAKE_B"]
    assert purposes.missing(["FAKE_B", "FAKE_A"]) == []
    assert purposes.unknown(["FAKE_B", "FAKE_A"]) == []


BAD = {
    "bad-yaml": ("schema_version: 1\ntests: [\n", "rx_purposes.yaml: "),
    "root-not-mapping": ("- 1\n", "rx_purposes.yaml: not a mapping"),
    "unknown-key": (GOOD + "extra: 1\n", "unknown keys ['extra']"),
    "schema-version": (GOOD.replace("schema_version: 1", "schema_version: 2"), "schema_version must be 1"),
    "tests-empty": ("schema_version: 1\ntests: {}\n", "tests must be a non-empty mapping"),
    "tests-list": ("schema_version: 1\ntests: [FAKE_A]\n", "tests must be a non-empty mapping"),
    "id-not-text": (GOOD.replace("FAKE_B:", "3:"), "3: a test id must be a non-empty string"),
    "entry-not-mapping": ("schema_version: 1\ntests:\n  FAKE_A: text\n", "FAKE_A: not a mapping"),
    "missing-field": (GOOD.replace('    checks: "Sends B"\n', ""), "FAKE_B: missing fields ['checks']"),
    "unknown-field": (GOOD + '    note: "B"\n', "FAKE_B: unknown fields ['note']"),
    "empty-value": (GOOD.replace('"Sends A"', '"  "'), "FAKE_A.checks: must be a non-empty single-line string"),
    "multiline-value": (GOOD.replace('"Sends A"', '"Sends\\nA"'), "FAKE_A.checks: must be a non-empty single-line"),
    "not-text": (GOOD.replace('"Sends A"', "3"), "FAKE_A.checks: must be a non-empty single-line string"),
}


@pytest.mark.parametrize("text, message", BAD.values(), ids=BAD.keys())
def test_refused(tmp_path, text, message):
    with pytest.raises(PurposesError) as error:
        load(write(tmp_path, text))
    assert message in str(error.value)


def test_refused_missing_file(tmp_path):
    with pytest.raises(PurposesError) as error:
        load(tmp_path / "absent.yaml")
    assert "absent.yaml" in str(error.value)


# The real file

def plan_ids() -> list:
    return [item.id for item in suites.discover_rx().items]


def test_real_file_matches_plan():
    """One entry per id of uart_rx.yaml, in plan order: a test without its description fails here."""
    real, ids = load(), plan_ids()
    assert ids  # The plan was found
    assert real.missing(ids) == [], "ids of uart_rx.yaml without a description"
    assert real.unknown(ids) == [], "descriptions of ids that uart_rx.yaml does not have"
    assert real.ids() == ids  # Same order


def test_real_file_ascii():
    DEFAULT_FILE.read_bytes().decode("ascii")


def code_files() -> list:
    files = [TUI_DIR / "hil_tui.py"]
    for folder in ("ui", "core", "plugins"):
        files += sorted((TUI_DIR / folder).rglob("*.py"))
    return files


def test_tui_code_names_no_test_id():
    """No string of the TUI code is a UART RX test id: the plan and rx_purposes.yaml are the only places."""
    ids = set(plan_ids())
    found = []
    for path in code_files():
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value in ids:
                found.append(f"{path.relative_to(TUI_DIR)}:{node.lineno} {node.value!r}")
    assert len(code_files()) > 10  # The folders were found
    assert not found, found
