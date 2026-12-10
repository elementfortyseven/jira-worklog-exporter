"""Tests for MainWindow export wiring -- Stage 5a."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from PySide6.QtCore import QDate, QSettings, Qt
from PySide6.QtWidgets import QListWidgetItem

from jwe.api.search import build_jql
from jwe.config import ExportConfig
from jwe.exporter import ExportProgress, ExportResult
from jwe.gui.main_window import MainWindow
from jwe.gui.theme.tokens import Accent, Status, Text
from jwe.i18n import diag, t

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _quick_export_gen(
    config: ExportConfig,
    cancel_event: threading.Event,
) -> Iterator[ExportProgress | ExportResult]:
    yield ExportProgress(issues_seen=3, worklogs_written=7)
    yield ExportResult(
        issues_seen=3,
        worklogs_written=7,
        total_time_spent_seconds=1800,
        output_path="/tmp/out.csv",
    )


def _failing_export_gen(
    config: ExportConfig,
    cancel_event: threading.Event,
) -> Iterator[ExportProgress | ExportResult]:
    raise RuntimeError("network timeout")
    yield  # make it a generator


@pytest.fixture
def isolated_settings(tmp_path: Path) -> QSettings:
    return QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)


@pytest.fixture
def mock_svc() -> MagicMock:
    svc = MagicMock()
    svc.load_token.return_value = None
    svc.run_export.side_effect = _quick_export_gen
    return svc


def _fill_auth(mw: MainWindow) -> None:
    mw.auth_widget.sa_panel.cloud_id_field.setText("cloud-id-abc")
    mw.auth_widget.sa_panel.email_field.setText("bot@serviceaccount.atlassian.com")
    mw.auth_widget.sa_panel.token_field.setText("secret")


def _add_one_user(mw: MainWindow, account_id: str = "acc-1") -> None:
    item = QListWidgetItem("Test User")
    item.setData(Qt.ItemDataRole.UserRole, account_id)
    mw.user_search_widget.selected_list.addItem(item)
    mw.user_search_widget.selection_changed.emit()


def _make_all_valid(mw: MainWindow, tmp_path: Path) -> None:
    _fill_auth(mw)
    _add_one_user(mw)
    mw.output_widget.output_dir_field.setText(str(tmp_path))


# ---------------------------------------------------------------------------
# M-1: export button click starts the worker (run_export called)
# ---------------------------------------------------------------------------


class TestExportWorkerStarted:
    def test_run_export_called_on_btn_click(
        self, qtbot, make_main_window, mock_svc: MagicMock, tmp_path: Path
    ) -> None:
        mw = make_main_window(service=mock_svc)
        _make_all_valid(mw, tmp_path)

        qtbot.mouseClick(mw.status_widget.export_btn, Qt.MouseButton.LeftButton)
        qtbot.waitUntil(
            lambda: mw.status_widget.export_btn.isEnabled(), timeout=3000
        )

        mock_svc.run_export.assert_called_once()

    def test_run_export_not_called_before_click(
        self, qtbot, isolated_settings: QSettings, mock_svc: MagicMock, tmp_path: Path
    ) -> None:
        mw = MainWindow(_settings=isolated_settings, service=mock_svc)
        qtbot.addWidget(mw)
        _make_all_valid(mw, tmp_path)

        mock_svc.run_export.assert_not_called()


# ---------------------------------------------------------------------------
# M-2: export button disabled while running
# ---------------------------------------------------------------------------


class TestExportBtnDisabledDuringExport:
    def test_export_btn_disabled_while_running(
        self, qtbot, make_main_window, tmp_path: Path
    ) -> None:
        started = threading.Event()
        unblock = threading.Event()

        def slow_gen(
            config: ExportConfig, cancel: threading.Event
        ) -> Iterator[ExportProgress | ExportResult]:
            started.set()
            unblock.wait(timeout=5.0)
            yield ExportResult(
                issues_seen=0,
                worklogs_written=0,
                total_time_spent_seconds=0,
                output_path=None,
            )

        mock_svc = MagicMock()
        mock_svc.load_token.return_value = None
        mock_svc.run_export.side_effect = slow_gen
        mw = make_main_window(service=mock_svc)
        _make_all_valid(mw, tmp_path)

        qtbot.mouseClick(mw.status_widget.export_btn, Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: started.is_set(), timeout=3000)

        assert not mw.status_widget.export_btn.isEnabled()

        unblock.set()
        qtbot.waitUntil(
            lambda: mw.status_widget.export_btn.isEnabled(), timeout=3000
        )


# ---------------------------------------------------------------------------
# M-3: export button re-enabled after finished
# ---------------------------------------------------------------------------


class TestExportBtnReenabledAfterFinished:
    def test_btn_re_enabled_after_successful_export(
        self, qtbot, make_main_window, mock_svc: MagicMock, tmp_path: Path
    ) -> None:
        mw = make_main_window(service=mock_svc)
        _make_all_valid(mw, tmp_path)

        qtbot.mouseClick(mw.status_widget.export_btn, Qt.MouseButton.LeftButton)
        qtbot.waitUntil(
            lambda: mw.status_widget.export_btn.isEnabled(), timeout=3000
        )

        assert mw.status_widget.export_btn.isEnabled()

    def test_progress_bar_stopped_after_finished(
        self, qtbot, make_main_window, mock_svc: MagicMock, tmp_path: Path
    ) -> None:
        mw = make_main_window(service=mock_svc)
        mw.show()
        qtbot.waitExposed(mw)
        _make_all_valid(mw, tmp_path)

        qtbot.mouseClick(mw.status_widget.export_btn, Qt.MouseButton.LeftButton)
        qtbot.waitUntil(
            lambda: mw.status_widget.export_btn.isEnabled(), timeout=3000
        )

        assert mw.status_widget.progress_bar.maximum() != 0


# ---------------------------------------------------------------------------
# M-4: export button re-enabled after failed
# ---------------------------------------------------------------------------


class TestExportBtnReenabledAfterFailed:
    def test_btn_re_enabled_after_failed_export(
        self, qtbot, make_main_window, tmp_path: Path
    ) -> None:
        mock_svc = MagicMock()
        mock_svc.load_token.return_value = None
        mock_svc.run_export.side_effect = _failing_export_gen
        mw = make_main_window(service=mock_svc)
        _make_all_valid(mw, tmp_path)

        qtbot.mouseClick(mw.status_widget.export_btn, Qt.MouseButton.LeftButton)
        qtbot.waitUntil(
            lambda: mw.status_widget.export_btn.isEnabled(), timeout=3000
        )

        assert mw.status_widget.export_btn.isEnabled()

    def test_log_panel_shows_error_after_failed(
        self, qtbot, make_main_window, tmp_path: Path
    ) -> None:
        mock_svc = MagicMock()
        mock_svc.load_token.return_value = None
        mock_svc.run_export.side_effect = _failing_export_gen
        mw = make_main_window(service=mock_svc)
        _make_all_valid(mw, tmp_path)

        qtbot.mouseClick(mw.status_widget.export_btn, Qt.MouseButton.LeftButton)
        qtbot.waitUntil(
            lambda: mw.status_widget.export_btn.isEnabled(), timeout=3000
        )

        assert "network timeout" in mw.status_widget.log_panel.toPlainText()


# ---------------------------------------------------------------------------
# M-5: _build_config collects account_ids
# ---------------------------------------------------------------------------


class TestBuildConfigAccountIds:
    def test_collects_single_account_id(
        self, qtbot, isolated_settings: QSettings, tmp_path: Path
    ) -> None:
        mw = MainWindow(_settings=isolated_settings)
        qtbot.addWidget(mw)
        _fill_auth(mw)
        _add_one_user(mw, account_id="acc-xyz")
        mw.output_widget.output_dir_field.setText(str(tmp_path))

        config = mw._build_config()

        assert "acc-xyz" in config.user_account_ids

    def test_collects_multiple_account_ids(
        self, qtbot, isolated_settings: QSettings, tmp_path: Path
    ) -> None:
        mw = MainWindow(_settings=isolated_settings)
        qtbot.addWidget(mw)
        _fill_auth(mw)
        _add_one_user(mw, account_id="acc-1")
        _add_one_user(mw, account_id="acc-2")
        mw.output_widget.output_dir_field.setText(str(tmp_path))

        config = mw._build_config()

        assert set(config.user_account_ids) == {"acc-1", "acc-2"}

    def test_empty_account_ids_when_no_users_selected(
        self, qtbot, isolated_settings: QSettings, tmp_path: Path
    ) -> None:
        mw = MainWindow(_settings=isolated_settings)
        qtbot.addWidget(mw)
        mw.output_widget.output_dir_field.setText(str(tmp_path))

        config = mw._build_config()

        assert config.user_account_ids == []


# ---------------------------------------------------------------------------
# M-6: _build_config collects from_date / to_date
# ---------------------------------------------------------------------------


class TestBuildConfigDates:
    def test_collects_from_date(
        self, qtbot, isolated_settings: QSettings
    ) -> None:
        mw = MainWindow(_settings=isolated_settings)
        qtbot.addWidget(mw)
        mw.filter_widget.from_date.setDate(QDate(2025, 1, 15))

        config = mw._build_config()

        assert config.from_date == date(2025, 1, 15)

    def test_collects_to_date(
        self, qtbot, isolated_settings: QSettings
    ) -> None:
        mw = MainWindow(_settings=isolated_settings)
        qtbot.addWidget(mw)
        mw.filter_widget.to_date.setDate(QDate(2025, 3, 20))

        config = mw._build_config()

        assert config.to_date == date(2025, 3, 20)


# ---------------------------------------------------------------------------
# M-7: cancel_event is passed to run_fn
# ---------------------------------------------------------------------------


class TestCancelEventPassedToRunFn:
    def test_cancel_event_is_threading_event(
        self, qtbot, make_main_window, tmp_path: Path
    ) -> None:
        received: list[threading.Event] = []

        def capturing_gen(
            config: ExportConfig, cancel: threading.Event
        ) -> Iterator[ExportProgress | ExportResult]:
            received.append(cancel)
            yield ExportResult(
                issues_seen=0,
                worklogs_written=0,
                total_time_spent_seconds=0,
                output_path=None,
            )

        mock_svc = MagicMock()
        mock_svc.load_token.return_value = None
        mock_svc.run_export.side_effect = capturing_gen
        mw = make_main_window(service=mock_svc)
        _make_all_valid(mw, tmp_path)

        qtbot.mouseClick(mw.status_widget.export_btn, Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: len(received) > 0, timeout=3000)

        assert isinstance(received[0], threading.Event)

    def test_cancel_event_not_set_at_start(
        self, qtbot, make_main_window, tmp_path: Path
    ) -> None:
        received: list[threading.Event] = []

        def capturing_gen(
            config: ExportConfig, cancel: threading.Event
        ) -> Iterator[ExportProgress | ExportResult]:
            received.append(cancel)
            yield ExportResult(
                issues_seen=0,
                worklogs_written=0,
                total_time_spent_seconds=0,
                output_path=None,
            )

        mock_svc = MagicMock()
        mock_svc.load_token.return_value = None
        mock_svc.run_export.side_effect = capturing_gen
        mw = make_main_window(service=mock_svc)
        _make_all_valid(mw, tmp_path)

        qtbot.mouseClick(mw.status_widget.export_btn, Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: len(received) > 0, timeout=3000)

        assert not received[0].is_set()


# ---------------------------------------------------------------------------
# JWE-39 acceptance follow-up: colour-coded export log lines
# ---------------------------------------------------------------------------


def _log_lines(mw: MainWindow) -> list[tuple[str, str]]:
    """(text, lower-case colour) per log line."""
    lines: list[tuple[str, str]] = []
    block = mw.status_widget.log_panel.document().begin()
    while block.isValid():
        color = block.begin().fragment().charFormat().foreground().color().name()
        lines.append((block.text(), color))
        block = block.next()
    return lines


def _config(**overrides: object) -> ExportConfig:
    config = ExportConfig(
        user_account_ids=["acc-1", "acc-2"],
        from_date=date(2025, 1, 15),
        to_date=date(2025, 2, 15),
        project_keys=["PROJ", "SUPP"],
    )
    for name, value in overrides.items():
        setattr(config, name, value)
    return config


class TestExportStartLogLines:
    def test_first_line_is_the_real_jql(self, make_main_window) -> None:
        mw = make_main_window(service=MagicMock())
        config = _config()
        mw._log_export_start(config)
        jql = build_jql(
            config.user_account_ids, config.from_date, config.to_date, config.project_keys
        )
        assert _log_lines(mw)[0] == (diag("status.log.jql", jql=jql), Accent.BASE.lower())

    def test_second_line_is_muted_search_hint(self, make_main_window) -> None:
        mw = make_main_window(service=MagicMock())
        mw._log_export_start(_config())
        assert _log_lines(mw)[1] == (diag("status.log.searching"), Text.TERTIARY.lower())

    def test_no_project_clause_without_project_keys(self, make_main_window) -> None:
        mw = make_main_window(service=MagicMock())
        mw._log_export_start(_config(project_keys=[]))
        assert "project in" not in _log_lines(mw)[0][0]

    def test_jql_skipped_without_users(self, make_main_window) -> None:
        mw = make_main_window(service=MagicMock())
        mw._log_export_start(_config(user_account_ids=[]))
        assert _log_lines(mw) == [(diag("status.log.searching"), Text.TERTIARY.lower())]

    def test_jql_skipped_without_dates(self, make_main_window) -> None:
        mw = make_main_window(service=MagicMock())
        mw._log_export_start(_config(from_date=None))
        assert _log_lines(mw) == [(diag("status.log.searching"), Text.TERTIARY.lower())]


class TestExportEndLogLines:
    def test_finished_logs_muted_summary(self, make_main_window) -> None:
        mw = make_main_window(service=MagicMock())
        mw.status_widget.start_progress_display()
        mw.status_widget.on_progress_updated(3, 7)
        mw._on_export_finished("/tmp/out.csv")
        summary = (diag("status.log.summary", issues=3, worklogs=7), Text.TERTIARY.lower())
        assert summary in _log_lines(mw)

    def test_finished_logs_done_line_in_ok_colour(self, make_main_window) -> None:
        mw = make_main_window(service=MagicMock())
        mw.status_widget.start_progress_display()
        mw._on_export_finished("/tmp/out.csv")
        done = (diag("status.log.export_complete", path="/tmp/out.csv"), Status.OK.lower())
        assert _log_lines(mw)[-1] == done

    def test_finished_with_file_replaces_log_with_result_row(self, make_main_window) -> None:
        mw = make_main_window(service=MagicMock())
        mw.status_widget.start_progress_display()
        mw._on_export_finished("/tmp/out.csv")
        assert mw.status_widget.log_panel.isHidden()
        assert not mw.status_widget._result_row.isHidden()

    def test_finished_without_file_keeps_log(self, make_main_window) -> None:
        mw = make_main_window(service=MagicMock())
        mw.status_widget.start_progress_display()
        mw._on_export_finished("")
        assert not mw.status_widget.log_panel.isHidden()
        assert mw.status_widget._result_row.isHidden()
        assert _log_lines(mw)[-1] == (diag("status.log.dry_run_complete"), Status.OK.lower())

    def test_finished_keeps_progress_bar(self, make_main_window) -> None:
        mw = make_main_window(service=MagicMock())
        mw.status_widget.start_progress_display()
        mw._on_export_finished("/tmp/out.csv")
        assert not mw.status_widget.progress_bar.isHidden()
        assert mw.status_widget.phase == "done"

    def test_failed_logs_error_line_in_err_colour(self, make_main_window) -> None:
        mw = make_main_window(service=MagicMock())
        mw.status_widget.start_progress_display()
        mw._on_export_failed("network timeout")
        error = (diag("status.log.error", message="network timeout"), Status.ERR.lower())
        assert _log_lines(mw)[-1] == error

    def test_failed_hides_progress_bar(self, make_main_window) -> None:
        mw = make_main_window(service=MagicMock())
        mw.status_widget.start_progress_display()
        mw._on_export_failed("network timeout")
        assert mw.status_widget.progress_bar.isHidden()
        assert mw.status_widget.phase == "stopped"

    def test_failed_writes_no_summary_line(self, make_main_window) -> None:
        mw = make_main_window(service=MagicMock())
        mw.status_widget.start_progress_display()
        mw._on_export_failed("network timeout")
        texts = [text for text, _ in _log_lines(mw)]
        assert diag("status.log.summary", issues=0, worklogs=0) not in texts

    def test_cancel_click_logs_muted_line(self, make_main_window) -> None:
        mw = make_main_window(service=MagicMock())
        mw.status_widget.start_progress_display()
        mw._on_cancel_clicked()
        assert _log_lines(mw)[-1] == (diag("status.log.cancelling"), Text.TERTIARY.lower())

    def test_cancelled_logs_muted_line_and_stops(self, make_main_window) -> None:
        mw = make_main_window(service=MagicMock())
        mw.status_widget.start_progress_display()
        mw._on_export_cancelled()
        assert _log_lines(mw)[-1] == (diag("status.log.cancelled"), Text.TERTIARY.lower())
        assert mw.status_widget.phase == "stopped"
        assert mw.status_widget.progress_bar.isHidden()


# ---------------------------------------------------------------------------
# Export guard: validation changes during an export keep the button disabled
# ---------------------------------------------------------------------------


def _mark_export_active(mw: MainWindow) -> None:
    """Flag a running export without a worker.

    The fixture teardown closes the window; with an export flagged active,
    closeEvent would open the modal close-during-export dialog and block the
    session, so the confirmation is stubbed to accept (as in Stage 5b tests).
    """
    mw._export_active = True
    mw._confirm_close_during_export = lambda: True  # type: ignore[method-assign]


class TestExportGuardDuringExport:
    def test_validation_change_during_export_keeps_btn_disabled(
        self, make_main_window, tmp_path: Path
    ) -> None:
        mw = make_main_window(service=MagicMock())
        _make_all_valid(mw, tmp_path)
        _mark_export_active(mw)
        mw.user_search_widget.selection_changed.emit()
        assert not mw.status_widget.export_btn.isEnabled()

    def test_validation_change_without_export_enables_btn(
        self, make_main_window, tmp_path: Path
    ) -> None:
        mw = make_main_window(service=MagicMock())
        _make_all_valid(mw, tmp_path)
        mw.status_widget.export_btn.setEnabled(False)
        mw.user_search_widget.selection_changed.emit()
        assert mw.status_widget.export_btn.isEnabled()

    def test_status_text_still_reflects_validity_during_export(
        self, make_main_window, tmp_path: Path
    ) -> None:
        mw = make_main_window(service=MagicMock())
        _make_all_valid(mw, tmp_path)
        _mark_export_active(mw)
        mw.user_search_widget.selection_changed.emit()
        assert mw.status_widget.status_label.text() == t("status.label.ready", mw._lang)

    def test_finish_re_enables_btn_after_guard(self, make_main_window, tmp_path: Path) -> None:
        mw = make_main_window(service=MagicMock())
        _make_all_valid(mw, tmp_path)
        _mark_export_active(mw)
        mw.status_widget.start_progress_display()
        mw.user_search_widget.selection_changed.emit()
        mw._on_export_finished("/tmp/out.csv")
        assert mw.status_widget.export_btn.isEnabled()

    def test_failure_re_enables_btn_after_guard(self, make_main_window, tmp_path: Path) -> None:
        mw = make_main_window(service=MagicMock())
        _make_all_valid(mw, tmp_path)
        _mark_export_active(mw)
        mw.status_widget.start_progress_display()
        mw._on_export_failed("network timeout")
        assert mw.status_widget.export_btn.isEnabled()

    def test_cancel_re_enables_btn_after_guard(self, make_main_window, tmp_path: Path) -> None:
        mw = make_main_window(service=MagicMock())
        _make_all_valid(mw, tmp_path)
        _mark_export_active(mw)
        mw.status_widget.start_progress_display()
        mw._on_export_cancelled()
        assert mw.status_widget.export_btn.isEnabled()
