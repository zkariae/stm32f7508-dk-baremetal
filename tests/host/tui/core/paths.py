"""Paths of the repository, whatever the folder of the TUI.

The root is the first folder above this file holding CMakePresets.json, so
moving the TUI changes nothing here but TUI_CONFIG. bench.yaml and
colors.yaml stay in HOST_CONFIG, shared with the pytest suite.

No Textual import.

Version: 1.0
Date: 04/12/2026
Author: Z. BEN-AKKA
History:
  1.0  04/12/2026  Initial version.
"""

from pathlib import Path

TUI_DIR = Path(__file__).resolve().parents[1]


def _repo_root(start: Path) -> Path:
    """First folder above start that holds CMakePresets.json."""
    for folder in start.parents:
        if (folder / "CMakePresets.json").is_file():
            return folder
    raise RuntimeError(f"no CMakePresets.json above {start}")


REPO = _repo_root(TUI_DIR)
HOST_DIR = REPO / "tests" / "host"
HIL_DIR = HOST_DIR / "hil"  # adapters/ and fixtures/
RX_CHECK = HOST_DIR / "rx_check" / "uart_rx_check.py"
HOST_CONFIG = HOST_DIR / "config"  # bench.yaml, colors.yaml
TUI_CONFIG = HOST_CONFIG  # TUI_DIR / "config" after the move
PROTOCOL_HEADER = REPO / "tests" / "firmware" / "hil_bench" / "inc" / "hil_protocol.h"
