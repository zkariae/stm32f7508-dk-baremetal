"""Build, flash and reset the board through the repository CMake build.

The recipes stay in the CMakeLists.txt files and the board's board.cmake:
this module only runs cmake --build <build folder> --target <firmware>-flash,
<reset> and <reset-sw>. The build folder is work/build/<board>, the folder of
the CMake preset named after the board; when it holds no CMakeCache.txt, the
module configures it first with cmake --preset <board>. A failing or hanging
cmake call raises ProgrammingFailure (protocol.md section 7.3). On the
hil.programmer logger, each cmake command is logged at INFO (shown live with
pytest --log-cli-level=INFO) and its output at DEBUG (log file only).
build_id() reads the hil_build.h of the image, the build the readiness banner
reports.

Version: 1.3
Date: 02/12/2026
Author: Z. BEN-AKKA
History:
  1.0  26/10/2026  Initial version.
  1.1  26/10/2026  Log each make command at INFO for live display.
  1.2  26/10/2026  Add the software reset (make reset-sw).
  1.3  02/12/2026  Build, flash and reset through CMake; configure the build folder when needed.
"""

import logging
import re
import subprocess
from pathlib import Path

from adapters.outcomes import ProgrammingFailure

OUTPUT_TAIL_LINES = 15  # cmake output lines kept in a failure message

log = logging.getLogger("hil.programmer")


class Programmer:
    """CMake targets of one firmware image."""

    def __init__(self, repo_root: Path, board: str, firmware_target: str, reset_target: str, timeout: float,
                 reset_sw_target: str | None = None):
        self.repo_root = Path(repo_root)
        self.board = board
        self.build_dir = self.repo_root / "work" / "build" / board  # binaryDir of the preset <board>
        self.firmware_target = firmware_target
        self.reset_target = reset_target
        self.timeout = timeout
        self.reset_sw_target = reset_sw_target  # None: no software reset on this bench

    def flash(self) -> None:
        """Build the image if needed and program it; the board then boots it."""
        self._build(f"{self.firmware_target}-flash")

    def reset(self) -> None:
        """Reset the board without reprogramming it."""
        self._build(self.reset_target)

    def reset_sw(self) -> None:
        """Software reset (SYSRESETREQ): the banner then reports reset=SW."""
        if self.reset_sw_target is None:
            raise ProgrammingFailure("no software reset target in the bench configuration")
        self._build(self.reset_sw_target)

    def build_id(self) -> str | None:
        """HIL_BUILD_ID of the last build of the image, or None if it was never built."""
        header = self.build_dir / self.firmware_target / "hil_build.h"
        if not header.is_file():
            return None
        match = re.search(r'#define HIL_BUILD_ID "([^"]*)"', header.read_text(encoding="ascii"))
        return match.group(1) if match else None

    def _build(self, target: str) -> None:
        # A fresh checkout, or a build folder wiped by hand: configure it first
        if not (self.build_dir / "CMakeCache.txt").is_file():
            self._run(f"--preset {self.board}", ["cmake", "-S", str(self.repo_root), "--preset", self.board])
        self._run(target, ["cmake", "--build", str(self.build_dir), "--target", target])

    def _run(self, name: str, command: list) -> None:
        log.info("RUN cmake %s", name)
        log.debug("RUN %s", " ".join(command))
        try:
            done = subprocess.run(command, capture_output=True, text=True, timeout=self.timeout, check=False)
        except subprocess.TimeoutExpired:
            raise ProgrammingFailure(f"cmake {name} did not finish within {self.timeout} s") from None
        except OSError as error:
            raise ProgrammingFailure(f"cmake {name} could not start: {error}") from None
        output = (done.stdout + done.stderr).strip()
        for line in output.splitlines():
            log.debug("cmake %s: %s", name, line)
        if done.returncode != 0:
            tail = "\n".join(output.splitlines()[-OUTPUT_TAIL_LINES:])
            raise ProgrammingFailure(f"cmake {name} failed (exit {done.returncode}):\n{tail}")
