"""Tests for StatusWidget -- JWE-39 export footer restyle."""

from __future__ import annotations

import pytest

from jwe.gui.widgets.status import StatusWidget


@pytest.fixture
def widget(qtbot) -> StatusWidget:
    w = StatusWidget()
    qtbot.addWidget(w)
    w.show()
    qtbot.waitExposed(w)
    return w


# ---------------------------------------------------------------------------
# Widget-level objectName
# ---------------------------------------------------------------------------


class TestExportFooterObjectName:
    def test_widget_objectname(self, widget: StatusWidget) -> None:
        assert widget.objectName() == "exportFooter"


# ---------------------------------------------------------------------------
# Button objectNames
# ---------------------------------------------------------------------------


class TestButtonObjectNames:
    def test_export_btn_has_primary_objectname(self, widget: StatusWidget) -> None:
        assert widget.export_btn.objectName() == "primaryBtn"

    def test_cancel_btn_has_ghost_objectname(self, widget: StatusWidget) -> None:
        assert widget.cancel_btn.objectName() == "ghostBtn"


# ---------------------------------------------------------------------------
# Counter subwidget structure
# ---------------------------------------------------------------------------


class TestCounterStructure:
    def test_has_issue_counter(self, widget: StatusWidget) -> None:
        assert hasattr(widget, "_issue_counter")

    def test_has_worklog_counter(self, widget: StatusWidget) -> None:
        assert hasattr(widget, "_worklog_counter")

    def test_issue_counter_num_lbl_objectname(self, widget: StatusWidget) -> None:
        assert widget._issue_counter.num_lbl.objectName() == "counterN"

    def test_issue_counter_unit_lbl_objectname(self, widget: StatusWidget) -> None:
        assert widget._issue_counter.unit_lbl.objectName() == "counterL"

    def test_worklog_counter_num_lbl_objectname(self, widget: StatusWidget) -> None:
        assert widget._worklog_counter.num_lbl.objectName() == "counterN"

    def test_worklog_counter_unit_lbl_objectname(self, widget: StatusWidget) -> None:
        assert widget._worklog_counter.unit_lbl.objectName() == "counterL"

    def test_issue_label_alias_matches_counter_num_lbl(
        self, widget: StatusWidget
    ) -> None:
        assert widget.issue_label is widget._issue_counter.num_lbl

    def test_worklog_label_alias_matches_counter_num_lbl(
        self, widget: StatusWidget
    ) -> None:
        assert widget.worklog_label is widget._worklog_counter.num_lbl


# ---------------------------------------------------------------------------
# Counter updates via on_progress_updated
# ---------------------------------------------------------------------------


class TestCounterUpdates:
    def test_issue_num_updated(self, widget: StatusWidget) -> None:
        widget.on_progress_updated(7, 42)
        assert widget._issue_counter.num_lbl.text() == "7"

    def test_worklog_num_updated(self, widget: StatusWidget) -> None:
        widget.on_progress_updated(7, 42)
        assert widget._worklog_counter.num_lbl.text() == "42"

    def test_zero_counts_shown(self, widget: StatusWidget) -> None:
        widget.on_progress_updated(0, 0)
        assert widget._issue_counter.num_lbl.text() == "0"
        assert widget._worklog_counter.num_lbl.text() == "0"

    def test_large_counts_shown(self, widget: StatusWidget) -> None:
        widget.on_progress_updated(1234, 56789)
        assert widget._issue_counter.num_lbl.text() == "1234"
        assert widget._worklog_counter.num_lbl.text() == "56789"


# ---------------------------------------------------------------------------
# Progress bar
# ---------------------------------------------------------------------------


class TestProgressBar:
    def test_progress_bar_objectname(self, widget: StatusWidget) -> None:
        assert widget.progress_bar.objectName() == "exportProgress"

    def test_progress_bar_height(self, widget: StatusWidget) -> None:
        assert widget.progress_bar.maximumHeight() == 6


# ---------------------------------------------------------------------------
# Log panel
# ---------------------------------------------------------------------------


class TestLogPanel:
    def test_log_panel_objectname(self, widget: StatusWidget) -> None:
        assert widget.log_panel.objectName() == "exportLog"


# ---------------------------------------------------------------------------
# Result row new elements
# ---------------------------------------------------------------------------


class TestResultRowElements:
    def test_result_badge_exists(self, widget: StatusWidget) -> None:
        assert hasattr(widget, "_result_badge")

    def test_result_badge_objectname(self, widget: StatusWidget) -> None:
        assert widget._result_badge.objectName() == "resultBadge"

    def test_result_badge_text_is_checkmark(self, widget: StatusWidget) -> None:
        assert widget._result_badge.text() == "✓"

    def test_result_done_label_exists(self, widget: StatusWidget) -> None:
        assert hasattr(widget, "_result_done_label")

    def test_result_done_label_objectname(self, widget: StatusWidget) -> None:
        assert widget._result_done_label.objectName() == "resultDone"

    def test_result_path_label_exists(self, widget: StatusWidget) -> None:
        assert hasattr(widget, "_result_path_label")

    def test_result_path_label_objectname(self, widget: StatusWidget) -> None:
        assert widget._result_path_label.objectName() == "resultPath"

    def test_result_path_label_empty_initially(self, widget: StatusWidget) -> None:
        assert widget._result_path_label.text() == ""


# ---------------------------------------------------------------------------
# show_result_buttons sets path and done label
# ---------------------------------------------------------------------------


class TestShowResultButtons:
    def test_show_result_buttons_sets_path_basename(
        self, widget: StatusWidget
    ) -> None:
        widget.show_result_buttons("/some/dir/jira_worklogs_2026.csv")
        assert widget._result_path_label.text() == "jira_worklogs_2026.csv"

    def test_show_result_buttons_path_is_basename_not_full(
        self, widget: StatusWidget
    ) -> None:
        widget.show_result_buttons("/some/dir/out.csv")
        assert "/" not in widget._result_path_label.text()

    def test_show_result_buttons_sets_done_label_non_empty(
        self, widget: StatusWidget
    ) -> None:
        widget.show_result_buttons("/out.csv")
        assert widget._result_done_label.text() != ""

    def test_show_result_buttons_done_label_is_uppercase(
        self, widget: StatusWidget
    ) -> None:
        widget.show_result_buttons("/out.csv")
        text = widget._result_done_label.text()
        assert text == text.upper()

    def test_path_not_set_before_show_result_buttons(
        self, widget: StatusWidget
    ) -> None:
        # show_result_buttons not called yet — path label must be empty.
        assert widget._result_path_label.text() == ""


# ---------------------------------------------------------------------------
# Idle chip / status_label toggle
# ---------------------------------------------------------------------------


class TestIdleChip:
    def test_idle_chip_hidden_initially(self, widget: StatusWidget) -> None:
        assert not widget._idle_chip.isVisible()

    def test_status_label_visible_initially(self, widget: StatusWidget) -> None:
        assert widget.status_label.isVisible()

    def test_set_export_enabled_true_shows_chip(self, widget: StatusWidget) -> None:
        widget.set_export_enabled(True)
        assert widget._idle_chip.isVisible()

    def test_set_export_enabled_true_hides_status_label(
        self, widget: StatusWidget
    ) -> None:
        widget.set_export_enabled(True)
        assert not widget.status_label.isVisible()

    def test_set_export_enabled_false_hides_chip(self, widget: StatusWidget) -> None:
        widget.set_export_enabled(True)
        widget.set_export_enabled(False)
        assert not widget._idle_chip.isVisible()

    def test_set_export_enabled_false_shows_status_label(
        self, widget: StatusWidget
    ) -> None:
        widget.set_export_enabled(True)
        widget.set_export_enabled(False)
        assert widget.status_label.isVisible()

    def test_idle_chip_ok_variant_when_enabled(self, widget: StatusWidget) -> None:
        widget.set_export_enabled(True)
        assert widget._idle_chip.property("variant") == "ok"

    def test_idle_chip_still_hidden_when_disabled(self, widget: StatusWidget) -> None:
        # Never enabled — chip must stay hidden even after multiple disable calls.
        widget.set_export_enabled(False)
        assert not widget._idle_chip.isVisible()


# ---------------------------------------------------------------------------
# retranslate_ui covers new elements
# ---------------------------------------------------------------------------


class TestRetranslateUiNewElements:
    def test_issue_unit_en(self, widget: StatusWidget) -> None:
        widget.retranslate_ui("en")
        assert widget._issue_counter.unit_lbl.text() == "ISSUES"

    def test_issue_unit_de(self, widget: StatusWidget) -> None:
        widget.retranslate_ui("de")
        assert widget._issue_counter.unit_lbl.text() == "VORGÄNGE"

    def test_worklog_unit_en(self, widget: StatusWidget) -> None:
        widget.retranslate_ui("en")
        assert widget._worklog_counter.unit_lbl.text() == "WORKLOGS"

    def test_worklog_unit_de(self, widget: StatusWidget) -> None:
        widget.retranslate_ui("de")
        assert widget._worklog_counter.unit_lbl.text() == "WORKLOGS"

    def test_retranslate_updates_chip_when_visible(self, widget: StatusWidget) -> None:
        widget.set_export_enabled(True)
        # Chip shows "READY" in EN; after switching to DE it must update.
        widget.retranslate_ui("de")
        assert widget._idle_chip.isVisible()
        # Chip label is set via set_state which uppercases — just check it's non-empty.
        from jwe.i18n import t
        expected = t("status.ready", "de").upper()
        assert widget._idle_chip._label.text() == expected

    def test_retranslate_does_not_show_chip_when_hidden(
        self, widget: StatusWidget
    ) -> None:
        # Chip is hidden (export not enabled) — retranslate must not show it.
        widget.retranslate_ui("de")
        assert not widget._idle_chip.isVisible()
