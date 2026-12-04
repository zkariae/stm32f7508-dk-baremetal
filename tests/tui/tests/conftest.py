"""Pytest setup of the TUI tests: the HIL adapters and fixtures on the path.

Some tests import adapters/ and fixtures/ of the HIL tests directly, as
core/session.py does. The folder comes from core/paths.py, so it does not
depend on where the TUI sits.

Version: 1.0
Date: 04/12/2026
Author: Z. BEN-AKKA
History:
  1.0  04/12/2026  Initial version.
"""

import sys

from core import paths

if str(paths.HIL_DIR) not in sys.path:
    sys.path.insert(0, str(paths.HIL_DIR))
