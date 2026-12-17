"""Headless tests of the report path the TUI shows after an export (C4, C6).

No board. HilApp runs on the fake bench of test_ui_commands.py; the last run
is a hand-made run folder of test_report.py in tmp_path, and Export writes
its report.md and report.html for real.

Checked: shown_path() gives a path relative to the repository, or the
absolute path outside it; after Export the message bar names report.md with
the run folder, on its one line, and the Export box names it too; a message
longer than the bar ends with an ellipsis on that line instead of wrapping
out of sight.
Quit (ctrl+l): no question without a run or once the report is exported; with
an unsaved report the save question opens with Yes focused; Yes writes both
files, quits and prints the path after the screen; No quits without a file;
Escape stays; a failed export keeps the TUI open with the error.

Not tested here: the rendering in a real terminal (checked by hand); the reasons of a failed export
(core/report.py errors are covered by test_report.py).

Version: 1.1
Date: 17/12/2026
Author: Z. BEN-AKKA
History:
  1.0  17/12/2026  Initial version.
  1.1  17/12/2026  The save question on Quit: Yes, No, Escape, no question, a failed export.
"""

import pytest

pytest.importorskip("textual")

from textual.widgets import Static  # noqa: E402

import test_report as reports  # noqa: E402
import test_ui_commands as ui  # noqa: E402
from core.paths import REPO  # noqa: E402
from ui import app as app_module  # noqa: E402
from ui.app import SAVE_QUESTION, ConfirmScreen, shown_path  # noqa: E402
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


# Save question on Quit

def asked(app) -> bool:
    return isinstance(app.screen, ConfirmScreen) and app.screen.question == SAVE_QUESTION


async def quit_and_answer(pilot, app, button: str | None) -> None:
    """ctrl+l, the save question, then a click on button (None: Escape)."""
    await pilot.press("ctrl+l")
    await ui.wait_for(pilot, lambda: asked(app), "the save question")
    if button is None:
        await pilot.press("escape")
    else:
        await pilot.click(f"#{button}")


def test_quit_without_a_run_asks_nothing():
    seen = {}

    async def scenario(pilot, app):
        await pilot.press("ctrl+l")
        await pilot.pause(0.3)
        seen["asked"] = asked(app)

    app = ui.drive(ui.Rig(), scenario)
    assert not seen["asked"] and app.return_code == 0


def test_quit_after_an_export_asks_nothing(tmp_path):
    folder = reports.hand_made(tmp_path)
    seen = {}

    async def scenario(pilot, app):
        app.last_folder = folder
        app.action_export()
        await ui.wait_for(pilot, lambda: "Report written" in ui.text(app, "#message"), "the export")
        await pilot.press("ctrl+l")
        await pilot.pause(0.3)
        seen["asked"] = asked(app)

    app = ui.drive(ui.Rig(), scenario)
    assert not seen["asked"] and app.return_code == 0


def test_quit_yes_writes_the_report_then_quits(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(app_module, "REPO", tmp_path)
    folder = reports.hand_made(tmp_path)
    shown = f"{folder.relative_to(tmp_path)}/report.md"
    seen = {}

    async def scenario(pilot, app):
        app.last_folder = folder
        await pilot.press("ctrl+l")
        await ui.wait_for(pilot, lambda: asked(app), "the save question")
        seen["focused"] = app.focused.id if app.focused is not None else None
        await pilot.click("#yes")
        await ui.wait_for(pilot, lambda: app.return_code is not None, "the exit")

    app = ui.drive(ui.Rig(), scenario)
    assert seen["focused"] == "yes"  # Yes is the default: No would lose the report
    assert (folder / "report.md").is_file() and (folder / "report.html").is_file()
    assert app.return_code == 0
    # Printed once the screen is gone (Textual writes the exit message on stderr)
    assert f"Report written: {shown} (+ report.html)" in capsys.readouterr().err


def test_quit_no_quits_without_the_report(tmp_path):
    folder = reports.hand_made(tmp_path)

    async def scenario(pilot, app):
        app.last_folder = folder
        await quit_and_answer(pilot, app, "no")
        await ui.wait_for(pilot, lambda: app.return_code is not None, "the exit")

    app = ui.drive(ui.Rig(), scenario)
    assert app.return_code == 0
    assert not (folder / "report.md").exists() and not (folder / "report.html").exists()


def test_quit_escape_stays_in_the_tui(tmp_path):
    folder = reports.hand_made(tmp_path)
    seen = {}

    async def scenario(pilot, app):
        app.last_folder = folder
        await quit_and_answer(pilot, app, None)
        await pilot.pause(0.3)
        seen["asked"], seen["code"] = asked(app), app.return_code
        seen["unsaved"] = app.report_unsaved

    ui.drive(ui.Rig(), scenario)
    assert not seen["asked"] and seen["code"] is None  # The question is closed, the TUI still runs
    assert seen["unsaved"]  # The next Quit asks again
    assert not (folder / "report.md").exists()


def test_quit_yes_with_a_failed_export_stays(tmp_path):
    missing = tmp_path / "removed-run"  # The run folder was removed: the report cannot be built
    seen = {}

    async def scenario(pilot, app):
        app.last_folder = missing
        await quit_and_answer(pilot, app, "yes")
        await ui.wait_for(pilot, lambda: "Report not written" in ui.text(app, "#message"), "the failure")
        await pilot.pause(0.3)
        seen["code"], seen["waiting"] = app.return_code, app.leave_after_export

    ui.drive(ui.Rig(), scenario)
    assert seen["code"] is None and not seen["waiting"]  # The error stays on screen, the TUI open
