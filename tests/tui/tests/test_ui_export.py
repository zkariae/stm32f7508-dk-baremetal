"""Headless tests of the report path the TUI shows after an export (C4, C6).

No board. HilApp runs on the fake bench of test_ui_commands.py; the last run
is a hand-made run folder of test_report.py in tmp_path, and Export writes
its report.md and report.html for real.

Checked: shown_path() gives a path relative to the repository, or the
absolute path outside it; after Export the message bar names report.md with
the run folder, on its one line, and the Export box names it too; a message
longer than the bar ends with an ellipsis on that line instead of wrapping
out of sight.

Not tested here: the rendering in a real terminal (checked by hand) and a
failed export (core/report.py errors are covered by test_report.py).

Version: 1.0
Date: 17/12/2026
Author: Z. BEN-AKKA
History:
  1.0  17/12/2026  Initial version.
"""

import pytest

pytest.importorskip("textual")

from textual.widgets import Static  # noqa: E402

import test_report as reports  # noqa: E402
import test_ui_commands as ui  # noqa: E402
from core.paths import REPO  # noqa: E402
from ui import app as app_module  # noqa: E402
from ui.app import shown_path  # noqa: E402
from ui.progress_box import ProgressBox  # noqa: E402

pytestmark = pytest.mark.ui

ELLIPSIS = "…"


def bar_line(app) -> str:
    """The one line of the message bar as drawn on the screen, padding stripped."""
    return app.query_one("#message", Static).render_line(0).text.strip()


def test_shown_path_inside_the_repository():
    path = REPO / "work" / "hil-results" / "20261217-142242-pytest" / "report.md"
    assert shown_path(path) == "work/hil-results/20261217-142242-pytest/report.md"


def test_shown_path_outside_the_repository(tmp_path):
    path = tmp_path / "run" / "report.md"
    assert shown_path(path) == str(path)


def test_export_names_the_report_path(tmp_path, monkeypatch):
    monkeypatch.setattr(app_module, "REPO", tmp_path)  # The run folder lies in the "repository"
    folder = reports.hand_made(tmp_path)
    shown = f"{folder.relative_to(tmp_path)}/report.md"
    seen = {}

    async def scenario(pilot, app):
        app.last_folder = folder
        app.action_export()
        await ui.wait_for(pilot, lambda: "Report written" in ui.text(app, "#message"), "the export")
        await pilot.pause()
        seen["message"] = ui.text(app, "#message")
        seen["line"] = bar_line(app)
        box = app.box
        seen["box"] = box.message if box is not None and isinstance(box, ProgressBox) else None

    ui.drive(ui.Rig(), scenario)
    assert (folder / "report.md").is_file() and (folder / "report.html").is_file()
    assert seen["message"] == f"Report written: {shown} (+ report.html)"
    assert seen["line"] == seen["message"]  # Whole, on the one line of the bar
    assert seen["box"] == f"Export done: {shown}"


def test_long_message_ends_with_an_ellipsis():
    long_path = "work/hil-results/" + "x" * 200 + "/report.md"
    seen = {}

    async def scenario(pilot, app):
        app._say(f"Report written: {long_path}", "green")
        await pilot.pause()
        seen["line"] = bar_line(app)

    ui.drive(ui.Rig(), scenario)
    assert seen["line"].startswith("Report written: work/hil-results/")
    assert seen["line"].endswith(ELLIPSIS)
