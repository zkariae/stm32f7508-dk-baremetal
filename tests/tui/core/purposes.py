"""Purposes of the UART RX tests: what each one proves, checks and expects.

rx_purposes.yaml (folder TUI_CONFIG of core/paths.py) holds one entry per id
of the UART RX plan (its header gives the format); this module reads and
checks it for the Purpose window of the Tests tab. No test id is written
here: a new test is a new entry of the file.

load() is strict and raises PurposesError naming the faulty field; the TUI
then keeps empty(), so every test shows "no description" and the error is
shown, without stopping the TUI. get() gives None for an id without an
entry. missing() and unknown() compare the entries with the ids of the plan,
which core/suites.py alone reads. The texts are returned as they are: the
caller writes them as Rich Text, never as markup.

No Textual import.

Version: 1.1
Date: 04/12/2026
Author: Z. BEN-AKKA
History:
  1.0  01/12/2026  Initial version.
  1.1  04/12/2026  Default file from core/paths.py.
"""

from dataclasses import dataclass
from pathlib import Path

import yaml

from core.paths import TUI_CONFIG

DEFAULT_FILE = TUI_CONFIG / "rx_purposes.yaml"
SCHEMA_VERSION = 1
FIELDS = ("purpose", "checks", "expected")


class PurposesError(Exception):
    """The purposes file is missing, unreadable or breaks the schema."""


@dataclass(frozen=True)
class Purpose:
    """The description of one test, already checked against the schema."""

    id: str
    purpose: str
    checks: str
    expected: str


class Purposes:
    """The descriptions of a file, in file order."""

    def __init__(self, purposes: list):
        self._by_id = {purpose.id: purpose for purpose in purposes}

    def get(self, test_id: str) -> Purpose | None:
        """The description of test_id, or None when the file has none."""
        return self._by_id.get(test_id)

    def ids(self) -> list:
        return list(self._by_id)

    def missing(self, ids) -> list:
        """The ids given that have no entry, in the order given."""
        return [test_id for test_id in ids if test_id not in self._by_id]

    def unknown(self, ids) -> list:
        """The entries whose id is not among the ids given, in file order."""
        known = set(ids)
        return [test_id for test_id in self._by_id if test_id not in known]


def empty() -> Purposes:
    """No description: what the TUI keeps when the file cannot be loaded."""
    return Purposes([])


def load(path: Path | str | None = None) -> Purposes:
    """Read and check the purposes file; raises PurposesError naming the faulty field."""
    path = Path(path) if path else DEFAULT_FILE
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as error:
        raise PurposesError(f"{path}: {error}") from error
    if not isinstance(data, dict):
        raise PurposesError(f"{path.name}: not a mapping")
    unknown = set(data) - {"schema_version", "tests"}
    if unknown:
        raise PurposesError(f"{path.name}: unknown keys {sorted(map(str, unknown))}")
    if data.get("schema_version") != SCHEMA_VERSION:
        raise PurposesError(f"{path.name}: schema_version must be {SCHEMA_VERSION}")
    raw = data.get("tests")
    if not isinstance(raw, dict) or not raw:
        raise PurposesError(f"{path.name}: tests must be a non-empty mapping")
    return Purposes([_purpose(test_id, entry) for test_id, entry in raw.items()])


def _purpose(test_id, entry) -> Purpose:
    if not isinstance(test_id, str) or not test_id.strip():
        raise PurposesError(f"{test_id!r}: a test id must be a non-empty string")
    if not isinstance(entry, dict):
        raise PurposesError(f"{test_id}: not a mapping")
    unknown = set(entry) - set(FIELDS)
    if unknown:
        raise PurposesError(f"{test_id}: unknown fields {sorted(map(str, unknown))}")
    missing = [field for field in FIELDS if field not in entry]
    if missing:
        raise PurposesError(f"{test_id}: missing fields {missing}")
    for field in FIELDS:
        value = entry[field]
        if not isinstance(value, str) or not value.strip() or "\n" in value or "\r" in value:
            raise PurposesError(f"{test_id}.{field}: must be a non-empty single-line string")
    return Purpose(test_id, *(entry[field] for field in FIELDS))
