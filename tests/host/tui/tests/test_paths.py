"""Host tests of core/paths.py: the repository root and what the TUI reads there.

No board, no Textual. Every path the TUI uses must exist, so moving the TUI
or one of its files without updating core/paths.py fails here first.

Not tested here: the use of these paths by each module (their own tests).

Version: 1.0
Date: 04/12/2026
Author: Z. BEN-AKKA
History:
  1.0  04/12/2026  Initial version.
"""

from pathlib import Path

import pytest

from core import paths

USED = {  # id: path the TUI reads
    "hil-adapters": paths.HIL_DIR / "adapters",
    "hil-fixtures": paths.HIL_DIR / "fixtures",
    "rx-check": paths.RX_CHECK,
    "bench": paths.HOST_CONFIG / "bench.yaml",
    "colors": paths.HOST_CONFIG / "colors.yaml",
    "commands": paths.TUI_CONFIG / "commands.yaml",
    "rx-purposes": paths.TUI_CONFIG / "rx_purposes.yaml",
    "run-options": paths.TUI_CONFIG / "run_options.yaml",
    "protocol-header": paths.PROTOCOL_HEADER,
}


def test_root_holds_cmake_presets():
    assert (paths.REPO / "CMakePresets.json").is_file()


def test_tui_dir_is_this_tui():
    assert paths.TUI_DIR == Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("path", USED.values(), ids=USED.keys())
def test_used_path_exists(path):
    assert path.exists(), path


def test_root_is_the_nearest_marker(tmp_path):
    (tmp_path / "CMakePresets.json").write_text("{}")
    inner = tmp_path / "x"
    inner.mkdir()
    (inner / "CMakePresets.json").write_text("{}")
    assert paths._repo_root(inner / "y" / "z") == inner


def test_no_marker_is_an_error(tmp_path):
    with pytest.raises(RuntimeError, match="CMakePresets.json"):
        paths._repo_root(tmp_path / "a" / "b")
